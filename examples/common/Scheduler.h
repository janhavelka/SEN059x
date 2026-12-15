#pragma once

#include "Exchange.h"
#include "SettingKeys.h"

namespace SEN059x::example {

// Example display policy, measured from the observation on the owner's millisecond clock.
inline constexpr std::uint32_t EXAMPLE_SAMPLE_MAX_AGE_MS = 1000;

// Owner policy after an acknowledged rate change: hold the wire with DE in receive before the
// verification FC03 at the new rate. On one SEN0592 (bench, 2026-12-14), the first of the
// probes at 2/10/20/30/50 ms after the ACK to answer was at 50 ms (4800 baud) and at 30 ms or
// less above.
inline constexpr std::uint64_t BAUD_SWITCH_HOLDOFF_US = 100000;

// Unattributed traffic and attribution recovery on the shared wire, across all bindings.
struct OwnerCounters {
  std::uint64_t discardedBytes = 0;  // RX discarded before dispatch or while settling a wire.
  std::uint64_t settlements = 0;     // Retired wires settled after the late-reply guard.
  std::uint64_t markers = 0;         // Attribution markers transmitted.
  std::uint64_t markerFailures = 0;  // Markers that ended without their distinct reply.
};

// Owner policy after a transmitted request ends without an attributable reply. A Modbus RTU
// master aborts the transaction when its response time-out, sized for the slowest slave,
// expires (Serial Line V1.02, section 2.4.1). A timeout here has already waited out the
// documented device maximum after the drain, so the wire stays reserved only for
// FieldCore-node's 20 ms inter-request gap plus the retired reply's serialization and one RTU
// closure. An exchange that ended earlier also keeps the rest of the device maximum.
inline constexpr std::uint32_t RETIRED_GUARD_US = 20000;

// Owner policy: a reply later than this after its request's wire settled is treated as
// impossible. It bounds how long an endpoint stays quarantined after its last failure.
// The guard already covers the documented device maximum, so this is margin for a device
// that answers later than documented.
inline constexpr std::uint64_t LATE_REPLY_HORIZON_US = 1000000;

// An endpoint whose last transmitted request ended without an attributable reply. Bit
// flags record the reply lengths (7, 8, 9 or 11 bytes) that could still arrive late.
struct QuarantinedEndpoint {
  Endpoint endpoint;
  std::uint8_t replyLengths = 0;
  std::uint64_t settledUs = 0;  // Last settlement of a failed request at this endpoint.
};

// All calls, including recovery, are bounded and serialized on the bus owner thread.
class SchedulerPort : public ExchangePort {
 public:
  // Passive adapter capability query. Must not reconfigure the UART or transmit.
  virtual bool supportsBaud(std::uint32_t baud) const = 0;
  // Select the host's 8N1 format on a settled line, in RX. Preserve the old rate on failure.
  virtual Status configure8N1(std::uint32_t baud) = 0;
  // A polling adapter can keep a late candidate in its FIFO until it has boundary evidence.
  // Both automatic and operator-triggered recovery consult this before consuming retired RX.
  virtual bool recoveryReady() const { return true; }
  // Confirm externally performed recovery of this retired endpoint. Success guarantees
  // local TX physically stopped (drained or reset), DE in RX, the remote source isolated
  // or reset, all old bytes/events retired, and an idle RTU boundary. A flush, silence,
  // or a local ID alone is insufficient. Never send a sensor request here.
  virtual bool confirmIsolation(const ExchangeRequest& retired) = 0;
};

struct ScheduledResult {
  std::uint64_t ticket = 0;  // Unique for the lifetime of this scheduler.
  std::uint32_t step = 0;
  std::uint32_t attempts = 0;  // Transmissions with at least one byte accepted.
  bool queueExpired = false;   // Deadline reached while waiting to transmit.
  Status status{Err::NO_DATA, 0, "Operation pending"};
  Status cleanup;
  std::uint64_t completedUs = 0;
  ExchangeResult exchange;  // Original request and last physical attempt, if any.
  // This ticket's raw observation, with quality, units and optional engineering value.
  // Quality stays Unobserved until a valid measurement reply completes the operation.
  Measurement measurement;
  // Typed histories as of logical completion, including prior observations after failure.
  // Raw reads leave both empty. Writes retain setting history and endpoint trust at completion.
  SampleSnapshot sampleHistory;
  ConfigurationSnapshot settingHistory;
  bool writeEndpointTrusted = false;
  // This ticket's addressed setting observation, present only for a qualified FC03 word.
  std::optional<ConfigurationObservation> settingObservation;
  // FC06 evidence, its verification and cleanup, retained together on the original ticket.
  std::optional<ConfigurationOperation> write;
};

struct TargetSelection {
  std::optional<DeviceModel> model;
  AddressPolicy policy = AddressPolicy::StandardUnicast;
  std::uint8_t address = 1;
  std::uint32_t baud = 115200;
};

enum class OwnerPhase { Idle, Queued, Active, Recovery };

struct OwnerActivity {
  OwnerPhase phase = OwnerPhase::Idle;
  // Next queued request, current wire request, or retired wire request during recovery.
  // Idle has no request, even when a terminal result is still waiting to be collected.
  std::optional<ExchangeRequest> request;
};

struct DriverDiagnostics {
  ExchangeResult exchange;
  std::uint64_t elapsedUs = 0;
  // Absent until the attempt finishes. A vendor TX can succeed even if cleanup fails.
  std::optional<Status> primary;
  std::optional<Status> cleanup;
};

// One scheduler per exclusively owned, initially settled bus. UART callbacks only wake
// service(). Never feed a saved buffer directly into a binding. Keep the port and scheduler
// alive through physical settlement, including after logical cancellation or reset.
class Scheduler {
 public:
  static constexpr std::size_t BINDINGS = 4;
  static constexpr std::size_t OPERATIONS = 4;

  // The application may withhold live admission until a sensor's power-on interval ends.
  // readyAtUs is an absolute timestamp on the port clock. Local console actions stay available.
  explicit Scheduler(SchedulerPort& port, std::uint64_t readyAtUs = 0)
      : port_(port), readyAtUs_(readyAtUs) {}
  // A successful bind starts a fresh generation even at the same address. A rejected bind
  // preserves the current binding and all work. Select DFRobotIsolated only on an isolated bus.
  Status bind(std::size_t slot, DeviceModel model, std::uint8_t address, std::uint32_t baud,
              AddressPolicy policy = AddressPolicy::StandardUnicast);
  void disable(std::size_t slot);
  // Passive view of an enabled binding, including an application-supplied initial selection.
  std::optional<TargetSelection> selectedTarget(std::size_t slot) const;
  // Local selection survives console attachment, including before choosing a model.
  TargetSelection localTarget(std::size_t slot) const;
  // Last 8N1 rate successfully applied to the shared adapter by this owner.
  std::optional<std::uint32_t> hostBaud() const { return hostBaud_; }
  bool supportsBaud(std::uint32_t baud) const { return port_.supportsBaud(baud); }
  // Select local context only on an idle, settled bus. An absent model is allowed before
  // the first bind. An explicit host baud command also applies 8N1 to the local adapter.
  Status selectLocalTarget(std::size_t slot, const TargetSelection& next, bool configureBaud);
  // Disable all bindings and cancel their work. Pending results and settlement survive reset.
  void reset();

  // deadlineUs is exclusive, absolute on port.nowUs(), and covers queueing and retries.
  // UINT64_MAX is reserved for the no-wake return from service().
  // retryOnce explicitly authorizes one new acquisition after a failed transmitted attempt.
  // A new distance/echo read starts ranging again. Only success assigns ticket.
  Status submit(std::size_t slot, MeasurementKind kind, std::uint64_t operationId,
                std::uint32_t step, std::uint64_t deadlineUs, bool retryOnce,
                std::uint64_t& ticket);
  // Read one documented setting at the binding's selected endpoint. Uses the same queue,
  // absolute deadline and ticket lifetime as submit(), with one attempt and no write. An
  // explicit endpoint must be the last known or the candidate from a possibly transmitted write.
  Status submitSettingRead(std::size_t slot, Setting setting, std::uint64_t operationId,
                           std::uint32_t step, std::uint64_t deadlineUs, std::uint64_t& ticket,
                           std::optional<Endpoint> at = std::nullopt);
  // Cost of one addressed FC03 on the selected endpoint, including serial time and closure.
  // Sum the selected SKU's table 1 maxima, or allow 50 ms per configuration word, plus
  // 100 us for turnaround and 1 ms scheduling margin. Assign budgetUs only for a valid span.
  Status readBudget(std::size_t slot, std::uint16_t reg, std::uint16_t count,
                    std::uint64_t& budgetUs) const;
  // Read one contiguous documented span in a single FC03. Keep both typed caches intact.
  // take() returns ordered exchange.words[0..wordCount) on success. No retries or splitting.
  Status submitRawRead(std::size_t slot, std::uint16_t reg, std::uint16_t count,
                       std::uint64_t operationId, std::uint32_t step, std::uint64_t deadlineUs,
                       std::uint64_t& ticket);
  // Preview an addressed write with readback, or a vendor send under the isolated profile. Requires
  // an enabled binding. No grant or live observation is needed. Copies the proposed endpoints,
  // typed word and current setting history to out on success. Does no I/O or admission.
  // Preview and confirmation report ILLEGAL_VALUE for an out-of-range word and DISALLOWED
  // for a destination or assigned address excluded by the selected write policy.
  Status previewWrite(std::size_t slot, Setting setting, SettingValue value,
                      ConfigurationOperation& out, WriteScope scope = WriteScope::Addressed) const;
  // The caller declares a physically isolated unit. A grant covers one admission on this
  // binding and session. Call sessionActivity for operator activity and on session changes.
  Status grantIsolatedMaintenance(std::size_t slot, std::uint64_t session);
  // Check the one-use grant for this binding and session without renewing its idle timeout.
  bool maintenanceGranted(std::size_t slot, std::uint64_t session) const;
  void sessionActivity(std::uint64_t session);
  void maintenanceOff() { grant_.reset(); }
  // Confirm one of the eight typed settings. Requires a grant, an idle, settled owner and an
  // observed endpoint. The exclusive deadline covers TX and addressed verification or vendor
  // send settlement. Following an uncertain outcome, settle the wire before explicit readback.
  Status submitWrite(std::size_t slot, Setting setting, SettingValue value, std::uint64_t session,
                     std::uint64_t operationId, std::uint32_t step, std::uint64_t deadlineUs,
                     std::uint64_t& ticket, WriteScope scope = WriteScope::Addressed);
  bool cancel(std::uint64_t ticket);
  // Copy and release exactly one terminal result. Until taken it occupies an operation slot,
  // including across later traffic, rebind and reset.
  bool take(std::uint64_t ticket, ScheduledResult& out);
  // One bounded exchange step. Wake on UART events or by the returned absolute time in us.
  // UINT64_MAX means no scheduled wake. The step also settles a retired wire after its guard.
  std::uint64_t service();

  // True when the wire is available to dispatch another operation.
  bool settled() const { return !exchange_; }
  // Absolute end of the late-reply guard on a retired wire, on the port clock. Empty when the
  // wire is settled, active, or still waiting for a failed hardware drain.
  std::optional<std::uint64_t> guardUntilUs() const;
  // Endpoints that need an attribution marker before their next request. An entry expires
  // LATE_REPLY_HORIZON_US after its last failure. While every entry is live, a newly retired
  // wire stays reserved until one expires, so no unresolved endpoint is ever evicted. When
  // no marker shape differs from the replies still at risk, requests to that endpoint end
  // unresolved without TX until the entry expires.
  static constexpr std::size_t QUARANTINE = 16;
  std::array<std::optional<QuarantinedEndpoint>, QUARANTINE> quarantine() const;
  bool quarantined(Endpoint at) const;
  // Extra deadline an application should add to a request for this binding's selected
  // endpoint, or for `at`, while that endpoint is quarantined: the marker's own budget.
  // Zero otherwise. A write's verification at a different intended endpoint needs both.
  std::uint64_t attributionBudgetUs(std::size_t slot, std::optional<Endpoint> at = {}) const;
  const OwnerCounters& counters() const { return counters_; }
  // Passive snapshot of the shared bus, across all bindings. Leaves queue order and tickets intact.
  OwnerActivity activity() const;
  // Latest admitted wire exchange on this bus, including active progress. Ticket collection,
  // queue expiry and physical recovery leave the completed attempt's evidence intact.
  std::optional<DriverDiagnostics> diagnostics() const;
  // On a retired exchange, poll physical drain once or consume one bounded UART batch.
  // During the late-reply guard, a complete, independently sourced and framed reply under the
  // sole old FC03 or FC06 context settles a fully transmitted request without publishing, and
  // other bytes are discarded. The guard ends RETIRED_GUARD_US after the terminal, or at the
  // end of the documented device maximum after the drain if that is later (cancel, reset or a
  // short deadline), plus the reply serialization and one RTU closure. A drain observed only
  // after the terminal restarts the full device maximum from it. After the guard, the wire
  // settles on one closure of silence with an empty FIFO and
  // the retired endpoint stays quarantined until an attribution marker is answered.
  // service() performs the same step. Returns true once settled.
  bool recover();
  // Immediate recovery for partial TX, lost/fragmented replies or failed hardware drain.
  // The adapter confirms physical isolation, RX and disposal of old callbacks (see above).
  // Success also clears the retired endpoint's quarantine.
  bool recoverIsolated();

  const Stats& stats() const { return stats_; }
  // Owner's monotonic microsecond epoch for absolute service wakes and deadlines.
  std::uint64_t nowUs() const { return port_.nowUs(); }
  // Same monotonic millisecond tick used to timestamp cached observations.
  std::uint32_t nowMs() const { return static_cast<std::uint32_t>(port_.nowUs() / 1000); }
  std::uint64_t physicalAttempts() const { return physicalAttempts_; }
  HealthSnapshot health(std::size_t slot) const;
  // Passive queries. Disabled and newly bound slots have no trusted endpoint or setting.
  bool endpointTrusted(std::size_t slot) const;
  // Last observed endpoint (initial selection before first contact) and the candidate left
  // by a possible address/baud write. Disabled slots return empty optionals.
  std::optional<Endpoint> endpoint(std::size_t slot) const;
  std::optional<Endpoint> possibleEndpoint(std::size_t slot) const;
  ConfigurationSnapshot settingSnapshot(std::size_t slot, Setting setting) const;
  // Most recently admitted write for this register on this binding. Preview is passive.
  std::optional<SettingValue> desiredSetting(std::size_t slot, Setting setting) const;
  SampleSnapshot snapshot(std::size_t slot, MeasurementKind kind, std::uint32_t nowMs,
                          std::uint32_t maxAgeMs) const;

 private:
  struct Binding {
    TargetSelection target;  // No model while disabled.
    MeasurementCache cache;
    Configuration configuration;
    std::array<std::optional<SettingValue>, SETTING_KEYS.size()> desired{};
    DeviceHealth health;

    std::uint64_t generation() const {
      return cache.snapshot(MeasurementKind::ProcessedDistance, 0, 0).bindingGeneration;
    }
  };
  enum class State { Free, Queued, Active, Done };
  enum class Route { Measurement, Setting, Raw };
  struct Operation {
    State state = State::Free;
    std::size_t binding = 0;
    Route route = Route::Measurement;
    bool retryOnce = false;
    ScheduledResult result;
  };

  std::optional<std::size_t> nextOperation() const;
  bool idle() const;
  Status configureHost(std::uint32_t baud);
  Status setTarget(std::size_t slot, const TargetSelection& next, bool forceBind,
                   bool configureBaud);
  Status enqueue(std::size_t slot, Route route, std::uint16_t reg, std::uint16_t count,
                 std::uint64_t operationId, std::uint32_t step, std::uint64_t deadlineUs,
                 bool retryOnce, std::uint64_t& ticket, const SettingValue* write = nullptr,
                 WriteScope scope = WriteScope::Addressed,
                 std::optional<Endpoint> at = std::nullopt);
  bool addressInUse(std::size_t slot, std::uint8_t address) const;
  Status selectEndpoint(Binding& binding, Endpoint at, bool configureBaud = true);
  Status startAttempt(Operation& op);
  void complete(Operation& op, Status status, std::uint64_t now, Status cleanup = Ok());
  Status beginVerification(Operation& op, ExchangeRequest request);
  Status startVerification(Operation& op);
  void finishAttempt();
  std::uint64_t queueWake(std::uint64_t wake) const;
  // Retired-wire handling, dispatch hygiene and attribution markers.
  void retire(const ExchangeResult& wire, bool marker,
              std::optional<Endpoint> responder = std::nullopt);
  bool settle(bool quarantine);
  bool settleRetired();
  std::uint64_t retiredWake() const;
  bool live(const std::optional<QuarantinedEndpoint>& entry) const;
  void unquarantine(Endpoint at);
  Status startMarker(Operation& op, Endpoint at, std::uint8_t replyLengths);
  void finishMarker();
  void finishHoldoff(Status status);
  SchedulerPort& port_;
  const std::uint64_t readyAtUs_;
  std::optional<std::uint32_t> hostBaud_;
  std::array<Binding, BINDINGS> bindings_{};
  std::array<Operation, OPERATIONS> operations_{};
  std::array<std::uint8_t, 11> rx_{};
  std::optional<Exchange> exchange_;  // Kept on the old baud throughout retirement.
  std::optional<DriverDiagnostics> lastDiagnostics_;
  Operation* active_ = nullptr;
  ConfigurationToken settingRead_;  // Active setting read or write verification.
  ConfigurationToken writeToken_;   // Exclusive from admission through verification.
  struct Grant {
    std::size_t slot;
    std::uint64_t session;
    std::uint64_t lastActivityUs;
  };
  std::optional<Grant> grant_;
  bool needsDrain_ = false;
  // Retired wire: guard span, absolute end once drained, endpoint and evidence class.
  std::uint64_t guardSpanUs_ = 0;
  std::optional<std::uint64_t> guardUntil_;
  Endpoint retiredEndpoint_{};
  std::uint8_t retiredReplyLength_ = 0;
  bool retiredQuarantines_ = false;
  bool retiredMarker_ = false;
  // Last unattributed RX activity seen by the owner; empty until any is seen.
  std::optional<std::uint64_t> lastRxUs_;
  std::array<std::optional<QuarantinedEndpoint>, QUARANTINE> quarantine_{};
  // Attribution marker in flight for active_, with its own health record.
  bool markerActive_ = false;
  bool markerForVerification_ = false;  // The marker precedes a write's verification FC03.
  Endpoint markerEndpoint_{};
  DeviceHealth markerHealth_;
  // Pending rate-change verification for active_ after its ACK.
  std::optional<std::uint64_t> verifyAtUs_;
  ExchangeRequest verifyRequest_{};
  OwnerCounters counters_{};
  std::size_t nextBinding_ = 0;
  std::uint64_t lastTicket_ = 0;
  std::uint64_t physicalAttempts_ = 0;
  Stats stats_{};
};

}  // namespace SEN059x::example
