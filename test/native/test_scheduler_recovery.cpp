#include <cstddef>
#include <cstdint>
#include <vector>

#include "SchedulerFixture.h"

namespace {
using namespace SEN059x;
using namespace SEN059x::example;
using scheduler_test::Timeline;

using Bytes = std::vector<std::uint8_t>;
constexpr auto DISTANCE = MeasurementKind::RealTimeDistance;
constexpr auto TEMPERATURE = MeasurementKind::Temperature;
const Bytes DISTANCE_REQUEST{1, 3, 1, 1, 0, 1, 0xD4, 0x36};
const Bytes TEMP_REQUEST{1, 3, 1, 2, 0, 1, 0x24, 0x36};
// DFRobot example 3 is also the FC03 response to a distance read of 300 mm.
const Bytes LATE_DISTANCE{1, 3, 2, 1, 0x2C, 0xB8, 0x09};
const Bytes LATE_EXCEPTION{1, 0x83, 2, 0xC0, 0xF1};
const Bytes TEMP_20_C{1, 3, 2, 0, 0xC8, 0xB9, 0xD2};
const Bytes TEMP_25_C{1, 3, 2, 0, 0xFA, 0x38, 0x07};
const Bytes PEER_REQUEST{2, 3, 1, 1, 0, 1, 0xD4, 0x05};
const Bytes PEER_REPLY{2, 3, 2, 2, 0xEF, 0xBC, 0xA8};

struct Fixture : Timeline {
  explicit Fixture(DeviceModel model = DeviceModel::SEN0591) {
    CHECK(owner.bind(0, model, 1, 115200));
    CHECK(owner.bind(1, DeviceModel::SEN0592, 2, 115200));
  }
  ScheduledResult take(std::uint64_t ticket, std::uint64_t id, std::uint32_t step, Err code) {
    const auto result = collect(ticket);
    CHECK(result.exchange.request.operationId == id);
    CHECK(result.step == step && result.status.code == code);
    return result;
  }
  SampleSnapshot sample(std::size_t slot, MeasurementKind kind) const {
    return owner.snapshot(slot, kind, static_cast<std::uint32_t>(port.time / 1000), 1000);
  }
};

void timeoutThenTemperature(DeviceModel model) {
  Fixture f(model);
  const auto seed = f.submit(0, TEMPERATURE, 36, 2);
  f.send(0, TEMP_REQUEST);
  f.drain(695);
  f.reply(10000, TEMP_20_C);
  f.take(seed, 36, 2, Err::OK);
  const auto before = f.sample(0, TEMPERATURE);
  CHECK(before.usable.measurement.value == 20 && before.raw.measurement.completedMs == 10);

  const auto distance = f.submit(0, DISTANCE, 37, 3, 160000);
  f.send(15000, DISTANCE_REQUEST);
  f.drain(15695);
  f.poll(160000);
  const auto failed = f.take(distance, 37, 3, Err::TIMEOUT);
  CHECK(failed.attempts == 1 && !failed.queueExpired && failed.exchange.txDrained);
  CHECK(failed.exchange.request.bindingGeneration == before.bindingGeneration);
  CHECK(failed.exchange.request.context.model == model);
  CHECK(!f.owner.settled() && f.owner.stats().timeouts == 1);
  const auto next = f.submit(0, TEMPERATURE, 38, 4);
  f.poll(170000);
  CHECK(f.port.writes.size() == 2 && !f.owner.recover());

  // Each has a complete FC03-shaped prefix. Source, closure, address and CRC still matter.
  f.port.deliver(LATE_DISTANCE, AckOrigin::LocalEcho);
  CHECK(!f.owner.recover());
  f.port.deliver(LATE_DISTANCE, AckOrigin::Unknown);
  CHECK(!f.owner.recover());
  f.port.deliver(PEER_REPLY);
  CHECK(!f.owner.recover());
  f.port.deliver({1, 3, 2, 1, 0x2C, 0xB8, 0x08});  // Alter the high CRC byte only.
  CHECK(!f.owner.recover());
  f.port.deliver(LATE_DISTANCE, AckOrigin::Device, false);
  CHECK(!f.owner.recover());
  f.port.deliver(LATE_DISTANCE);
  f.port.frameStarted = false;  // A CRC-valid suffix of an already fragmented frame.
  CHECK(!f.owner.recover());
  f.poll(180000);
  CHECK(!f.owner.settled() && f.port.writes.size() == 2);
  f.port.deliver(LATE_DISTANCE);
  CHECK(f.owner.recover() && f.owner.settled());
  const auto after = f.sample(0, TEMPERATURE);
  CHECK(after.raw.sampleGeneration == before.raw.sampleGeneration);
  CHECK(after.usable.sampleGeneration == before.usable.sampleGeneration);
  CHECK(after.raw.measurement.rawWord == 200 && after.usable.measurement.completedMs == 10);
  CHECK(f.sample(0, DISTANCE).raw.freshness == Freshness::NeverSampled);
  CHECK(f.owner.health(0).totalFailures == 1 && f.owner.health(0).totalSuccess == 1);
  CHECK(f.owner.stats().failCount == 1 && f.owner.stats().successCount == 1);
  CHECK(f.owner.physicalAttempts() == 2 && f.port.writes.size() == 2);
  ScheduledResult pending;
  CHECK(!f.owner.take(next, pending));
  f.send(181000, TEMP_REQUEST);
  f.drain(181695);
  f.reply(191000, TEMP_25_C);
  const auto result = f.take(next, 38, 4, Err::OK);
  CHECK(result.exchange.request.context.startRegister == 0x0102);
  CHECK(f.sample(0, TEMPERATURE).usable.measurement.value == 25);
  CHECK(f.sample(0, TEMPERATURE).raw.measurement.completedMs == 191);
  CHECK(f.owner.stats().successCount == 2 && f.owner.stats().failCount == 1);
  CHECK(f.owner.stats().retryCount == 0 && f.owner.physicalAttempts() == 3);
}

// Real-time plus temperature (the DFRobot SEN0754 sample frame) and processed through
// temperature, at address 1. Replies: 751 mm and 25.0 C, then 751/751 mm and 25.0 C.
const Bytes MARKER_REQUEST{1, 3, 1, 1, 0, 2, 0x94, 0x37};
const Bytes MARKER_REPLY{1, 3, 4, 2, 0xEF, 0, 0xFA, 0x4A, 0x3D};
const Bytes WIDE_MARKER_REQUEST{1, 3, 1, 0, 0, 3, 0x04, 0x37};
const Bytes WIDE_MARKER_REPLY{1, 3, 6, 2, 0xEF, 2, 0xEF, 0, 0xFA, 0x45, 0x4E};

void silentTimeoutMarker(DeviceModel model) {
  Fixture f(model);
  const auto distance = f.submit(0, DISTANCE, 80, 1, 160000);
  f.send(0, DISTANCE_REQUEST);
  f.drain(695);
  f.poll(160000);
  f.take(distance, 80, 1, Err::TIMEOUT);
  // Guard: the 20 ms owner gap, the 7-byte reply and one closure after the timeout.
  constexpr std::uint64_t GUARD_END = 160000 + RETIRED_GUARD_US + 608 + 1750;
  CHECK(f.owner.guardUntilUs() == GUARD_END && !f.owner.settled());
  const auto temperature = f.submit(0, TEMPERATURE, 81, 1, 900000);
  const auto peer = f.submit(1, DISTANCE, 82, 1, 900000);
  f.port.deliver({0x55});  // Noise inside the guard is discarded and never attributed.
  f.poll(170000);
  CHECK(f.owner.counters().discardedBytes == 1 && f.port.writes.size() == 1);
  f.poll(GUARD_END - 1);
  CHECK(!f.owner.settled() && f.port.writes.size() == 1);

  // After the guard the wire settles on a quiet line. The peer needs no marker.
  f.send(GUARD_END, PEER_REQUEST);
  CHECK(f.owner.quarantined({1, 115200}) && f.owner.counters().settlements == 1);
  f.drain(GUARD_END + 695);
  f.reply(GUARD_END + 10000, PEER_REPLY);
  f.take(peer, 82, 1, Err::OK);

  // The old reply arriving between settlement and dispatch is discarded by the idle check,
  // and dispatch waits for one closure of silence.
  f.port.deliver(LATE_DISTANCE);
  f.poll(GUARD_END + 20000);
  CHECK(f.port.writes.size() == 2 && f.port.pending.empty());
  constexpr std::uint64_t MARKER_START = GUARD_END + 21750;
  f.send(MARKER_START, MARKER_REQUEST);
  CHECK(f.owner.counters().markers == 1);
  f.drain(MARKER_START + 695);
  // The old 7-byte reply arrives during the 9-byte marker: no attribution, no temperature.
  f.reply(MARKER_START + 10000, LATE_DISTANCE);
  const auto unresolved = f.take(temperature, 81, 1, Err::LINK_LOST);
  CHECK(unresolved.attempts == 0 && unresolved.exchange.txAccepted == 0);
  CHECK(unresolved.measurement.quality == MeasurementQuality::Unobserved);
  CHECK(f.sample(0, TEMPERATURE).raw.freshness == Freshness::NeverSampled);
  CHECK(f.sample(0, DISTANCE).raw.freshness == Freshness::NeverSampled);
  CHECK(f.owner.quarantined({1, 115200}) && f.owner.counters().markerFailures == 1);
  CHECK(f.owner.counters().discardedBytes == 8);  // Noise plus the stale reply before TX.
  CHECK(f.owner.health(0).totalSuccess == 0 && f.owner.health(0).totalFailures == 1);
  CHECK(!f.owner.settled() && f.owner.guardUntilUs());

  // A wider marker avoids both lengths at risk. Its answer clears the quarantine.
  const auto markerGuardEnd = *f.owner.guardUntilUs();
  const auto retry = f.submit(0, TEMPERATURE, 83, 1, markerGuardEnd + 2000000);
  f.send(markerGuardEnd, WIDE_MARKER_REQUEST);
  f.drain(markerGuardEnd + 695);
  CHECK(f.port.writes.size() == 4);
  f.reply(markerGuardEnd + 700000, WIDE_MARKER_REPLY);
  CHECK(!f.owner.quarantined({1, 115200}) && f.port.writes.size() == 4);
  f.send(markerGuardEnd + 700000, TEMP_REQUEST);
  CHECK(f.sample(0, DISTANCE).raw.freshness == Freshness::NeverSampled);
  f.drain(markerGuardEnd + 700695);
  f.reply(markerGuardEnd + 800000, TEMP_25_C);
  const auto result = f.take(retry, 83, 1, Err::OK);
  CHECK(result.attempts == 1 && f.sample(0, TEMPERATURE).usable.measurement.value == 25);
  CHECK(f.owner.health(0).totalSuccess == 1 && f.owner.counters().markers == 2);
  CHECK(f.owner.physicalAttempts() == 5 && f.owner.settled());
}

// Retire a silent real-time read on binding 0 and settle it after its guard.
std::uint64_t silentDistance(Fixture& f, std::uint64_t id) {
  const auto start = f.port.time;
  const auto ticket = f.submit(0, DISTANCE, id, 1, start + 160000);
  f.send(start, DISTANCE_REQUEST);
  f.drain(start + 695);
  f.poll(start + 160000);
  f.take(ticket, id, 1, Err::TIMEOUT);
  const auto guardEnd = *f.owner.guardUntilUs();
  f.poll(guardEnd);
  CHECK(f.owner.settled() && f.owner.quarantined({1, 115200}));
  return guardEnd;
}

// A marker that stays silent ends the waiting request unresolved and settles after its guard.
void silentMarker(Fixture& f, std::uint64_t id, const Bytes& marker) {
  const auto start = f.port.time;
  const auto ticket = f.submit(0, TEMPERATURE, id, 1, start + 3000000);
  f.send(start, marker);
  f.drain(start + 695);
  while (f.owner.activity().phase == OwnerPhase::Active) {
    f.poll(f.port.time + 1000);
  }
  const auto result = f.take(ticket, id, 1, Err::LINK_LOST);
  CHECK(result.attempts == 0 && result.exchange.txAccepted == 0);
  f.poll(*f.owner.guardUntilUs());
  CHECK(f.owner.settled() && f.owner.quarantined({1, 115200}));
}

// The caller only follows returned wakes: no RX, no recover(). The retired wire still
// settles after its guard and the queued peer completes before its deadline.
void wakeDrivenSettlement() {
  Fixture f;
  const auto distance = f.submit(0, DISTANCE, 100, 1, 160000);
  const auto peer = f.submit(1, DISTANCE, 101, 1, 400000);
  f.send(0, DISTANCE_REQUEST);
  auto wake = f.poll(695);
  for (unsigned i = 0; i < 10000 && f.port.writes.size() < 2; ++i) {
    CHECK(wake != UINT64_MAX);
    wake = f.poll(std::max(wake, f.port.time));
  }
  CHECK(f.port.writes.size() == 2 && f.port.writes.back() == PEER_REQUEST);
  constexpr std::uint64_t GUARD = RETIRED_GUARD_US + 608 + 1750;
  CHECK(f.port.time >= 160000 + GUARD && f.port.time < 160000 + GUARD + 2000);
  f.take(distance, 100, 1, Err::TIMEOUT);
  f.drain(f.port.time + 695);
  f.reply(f.port.time + 10000, PEER_REPLY);
  f.take(peer, 101, 1, Err::OK);
}

// A late exception has no reply length, so it cannot stand in for a retired marker's reply.
void exceptionCannotClearMarker() {
  Fixture f;
  silentDistance(f, 110);
  const auto start = f.port.time;
  const auto ticket = f.submit(0, TEMPERATURE, 111, 1, start + 3000000);
  f.send(start, MARKER_REQUEST);
  f.drain(start + 695);
  while (f.owner.activity().phase == OwnerPhase::Active) {
    f.poll(f.port.time + 1000);
  }
  f.take(ticket, 111, 1, Err::LINK_LOST);
  CHECK(!f.owner.settled() && f.owner.guardUntilUs());
  f.port.deliver(LATE_EXCEPTION);
  CHECK(!f.owner.recover() && f.owner.quarantined({1, 115200}));
  f.poll(*f.owner.guardUntilUs());
  CHECK(f.owner.settled() && f.owner.quarantined({1, 115200}));
  CHECK(f.sample(0, TEMPERATURE).raw.freshness == Freshness::NeverSampled);
}

// After 7-, 9- and 11-byte failures no marker can be told apart, so requests end
// unresolved without TX. The entry expires LATE_REPLY_HORIZON_US after the last failure.
void markerShapesExhausted() {
  Fixture f;
  silentDistance(f, 120);
  silentMarker(f, 121, MARKER_REQUEST);
  silentMarker(f, 122, WIDE_MARKER_REQUEST);
  const auto lastSettled = f.port.time;
  const auto writes = f.port.writes.size();
  const auto ticket = f.submit(0, TEMPERATURE, 123, 1, lastSettled + 3000000);
  f.poll(lastSettled + 1000);
  const auto blocked = f.take(ticket, 123, 1, Err::LINK_LOST);
  CHECK(blocked.attempts == 0 && f.port.writes.size() == writes && f.owner.settled());
  CHECK(f.owner.attributionBudgetUs(0) == 0);
  f.poll(lastSettled + LATE_REPLY_HORIZON_US - 1);
  CHECK(f.owner.quarantined({1, 115200}));
  f.poll(lastSettled + LATE_REPLY_HORIZON_US);
  CHECK(!f.owner.quarantined({1, 115200}));
  const auto fresh = f.submit(0, TEMPERATURE, 124, 1, f.port.time + 200000);
  f.send(f.port.time, TEMP_REQUEST);  // Past the horizon the request goes out directly.
  f.drain(f.port.time + 695);
  f.reply(f.port.time + 10000, TEMP_25_C);
  f.take(fresh, 124, 1, Err::OK);
}

// A full table of live entries keeps the next retired wire reserved instead of evicting
// unresolved evidence. It settles once the oldest entry passes the horizon.
void quarantineCapacity() {
  Timeline t;
  std::uint64_t firstSettled = 0;
  for (std::size_t i = 0; i <= Scheduler::QUARANTINE; ++i) {
    const auto address = static_cast<std::uint8_t>(10 + i);
    CHECK(t.owner.bind(0, DeviceModel::SEN0591, address, 115200));
    const auto start = t.port.time;
    // Address reads (50 ms owner allowance) with 1 ms deadlines retire every 53 ms, so all
    // 17 requests fail within one horizon of the first settlement.
    std::uint64_t ticket = 0;
    CHECK(t.owner.submitRawRead(0, 0x0200, 1, 130 + i, 1, start + 1000, ticket));
    t.poll(start);
    CHECK(t.port.writes.size() == i + 1 && t.port.writes.back()[0] == address);
    t.drain(start + 695);
    t.poll(start + 1000);
    ScheduledResult result;
    CHECK(t.owner.take(ticket, result) && result.status.code == Err::TIMEOUT);
    t.poll(*t.owner.guardUntilUs());
    if (i == 0) {
      firstSettled = t.port.time;
    }
    CHECK(t.owner.settled() == (i < Scheduler::QUARANTINE));
  }
  CHECK(!t.owner.quarantined({10 + Scheduler::QUARANTINE, 115200}) &&
        t.owner.quarantined({10, 115200}));
  t.poll(firstSettled + LATE_REPLY_HORIZON_US);
  CHECK(t.owner.settled() && !t.owner.quarantined({10, 115200}));
  CHECK(t.owner.quarantined({10 + Scheduler::QUARANTINE, 115200}));
}

// The marker never outlives the waiting ticket: a short deadline ends both together.
void markerBoundedByDeadline() {
  Fixture f;
  silentDistance(f, 140);
  const auto start = f.port.time;
  const auto ticket = f.submit(0, TEMPERATURE, 141, 1, start + 50000);
  f.send(start, MARKER_REQUEST);
  f.drain(start + 695);
  f.poll(start + 49999);
  CHECK(f.owner.activity().phase == OwnerPhase::Active);
  f.poll(start + 50000);
  const auto result = f.take(ticket, 141, 1, Err::LINK_LOST);
  CHECK(result.completedUs == start + 50000 && f.port.writes.size() == 2);
}

// Confirmed isolation after the wire already settled retires the endpoint's quarantine.
void isolationAfterSettlement() {
  Fixture f;
  silentDistance(f, 150);
  CHECK(f.owner.recoverIsolated() && f.owner.quarantined({1, 115200}));
  f.port.isolationVerified = true;
  CHECK(f.owner.recoverIsolated() && !f.owner.quarantined({1, 115200}));
}

void cancelDuringDrainAndRebind() {
  Fixture f;
  const auto oldGeneration = f.sample(0, DISTANCE).bindingGeneration;
  const auto old = f.submit(0, DISTANCE, 40, 3);
  const auto peer = f.submit(1, DISTANCE, 41, 0);
  f.port.drained = false;
  f.send(0, DISTANCE_REQUEST);
  f.poll(300);
  CHECK(f.owner.cancel(old));
  f.owner.disable(0);
  CHECK(f.owner.bind(0, DeviceModel::SEN0592, 1, 115200));
  const auto rebound = f.submit(0, TEMPERATURE, 40, 3);
  CHECK(rebound != old && !f.owner.cancel(old));
  const auto newGeneration = f.sample(0, TEMPERATURE).bindingGeneration;
  CHECK(newGeneration != oldGeneration);
  f.poll(600);
  CHECK(!f.owner.recover() && f.port.transmitting && f.port.reads == 0);
  f.port.time = 695;
  f.port.drained = true;
  CHECK(!f.owner.recover() && !f.port.transmitting);
  // A drain seen after the cancel starts the whole device window then: the 140 ms SEN0591
  // maximum, the 7-byte reply and one closure.
  CHECK(f.owner.guardUntilUs() == 695u + 140000u + 608u + 1750u);
  f.poll(143000);
  CHECK(f.port.writes.size() == 1 && !f.owner.settled());
  f.port.deliver(LATE_DISTANCE);
  CHECK(f.owner.recover() && f.owner.quarantine()[0] == std::nullopt);
  CHECK(f.owner.health(0).totalSuccess == 0 && f.owner.health(0).totalFailures == 0);
  CHECK(f.sample(0, DISTANCE).raw.freshness == Freshness::NeverSampled);
  CHECK(f.sample(0, TEMPERATURE).usable.freshness == Freshness::NeverSampled);

  f.send(161000, PEER_REQUEST);
  const auto cancelled = f.take(old, 40, 3, Err::ABORTED);
  CHECK(cancelled.attempts == 1 && cancelled.exchange.request.bindingGeneration == oldGeneration);
  CHECK(cancelled.exchange.request.context.model == DeviceModel::SEN0591);
  f.drain(161695);
  f.reply(210000, PEER_REPLY);
  f.take(peer, 41, 0, Err::OK);
  CHECK(f.owner.health(1).totalSuccess == 1);
  CHECK(f.sample(1, DISTANCE).usable.measurement.value == 751);
  f.send(211000, TEMP_REQUEST);
  CHECK(!f.owner.cancel(old));
  f.drain(211695);
  f.reply(230000, TEMP_25_C);
  const auto fresh = f.take(rebound, 40, 3, Err::OK);
  CHECK(fresh.exchange.request.bindingGeneration == newGeneration);
  CHECK(fresh.exchange.request.context.model == DeviceModel::SEN0592);
  CHECK(f.sample(0, TEMPERATURE).raw.measurement.completedMs == 230);
  CHECK(f.owner.stats().successCount == 2 && f.owner.stats().failCount == 1);
  CHECK(f.owner.stats().timeouts == 0 && f.owner.physicalAttempts() == 3);
}

// A cancel soon after the drain must not shorten the device window: a SEN0591 processed
// read may answer up to 750 ms later, and that reply must not count as a lost link.
void cancelKeepsDeviceWindow() {
  Fixture f;
  const auto processed = f.submit(0, MeasurementKind::ProcessedDistance, 43, 0, 1000000);
  f.send(0, {1, 3, 1, 0, 0, 1, 0x85, 0xF6});
  f.drain(695);
  f.poll(5000);
  CHECK(f.owner.cancel(processed));
  f.take(processed, 43, 0, Err::ABORTED);
  CHECK(f.owner.guardUntilUs() == 695u + 750000u + 608u + 1750u);
  const auto next = f.submit(0, TEMPERATURE, 44, 0, 2000000);
  f.poll(299000);
  CHECK(f.port.writes.size() == 1 && !f.owner.settled());
  f.port.time = 300000;
  f.port.deliver(LATE_DISTANCE);
  CHECK(f.owner.recover() && !f.owner.quarantined({1, 115200}));
  CHECK(f.owner.counters().markers == 0 && f.owner.counters().markerFailures == 0);
  CHECK(f.sample(0, MeasurementKind::ProcessedDistance).raw.freshness == Freshness::NeverSampled);
  f.send(301000, TEMP_REQUEST);
  f.drain(301695);
  f.reply(320000, TEMP_25_C);
  f.take(next, 44, 0, Err::OK);
  CHECK(f.owner.health(0).totalFailures == 0 && f.owner.stats().timeouts == 0);
}

void separateFramesCannotPublish() {
  Fixture f;
  const auto ticket = f.submit(0, TEMPERATURE, 42, 0);
  const auto peer = f.submit(1, DISTANCE, 43, 0);
  f.send(0, TEMP_REQUEST);
  f.drain(695);
  f.port.deliver({1, 3, 2});
  f.port.frameClosed = false;
  f.poll(5200);
  // The driver first reports the intervening RTU boundary on the second batch.
  // Joining the two would produce the CRC-valid 30.0 degree manufacturer frame.
  f.reply(8000, {1, 0x2C, 0xB8, 0x09});
  const auto result = f.take(ticket, 42, 0, Err::FRAME_ERROR);
  CHECK(result.exchange.wireGapError && !f.owner.settled());
  CHECK(result.measurement.quality == MeasurementQuality::Unobserved);
  CHECK(f.sample(0, TEMPERATURE).raw.freshness == Freshness::NeverSampled);
  CHECK(f.sample(0, TEMPERATURE).usable.freshness == Freshness::NeverSampled);
  CHECK(f.owner.health(0).totalSuccess == 0 && f.owner.health(0).totalFailures == 1);
  f.poll(9000);
  CHECK(f.port.writes.size() == 1 && f.owner.stats().frameErrors == 1);
  f.port.deliver(TEMP_25_C);
  CHECK(f.owner.recover());
  f.send(10000, PEER_REQUEST);
  f.drain(10695);
  f.reply(150000, PEER_REPLY);
  f.take(peer, 43, 0, Err::OK);
}

void retainedObservationAfterRebind() {
  Fixture f;
  const auto first = f.submit(0, TEMPERATURE, 44, 0);
  const auto second = f.submit(0, TEMPERATURE, 45, 0);
  f.send(0, TEMP_REQUEST);
  f.drain(695);
  f.reply(10000, TEMP_20_C);
  f.send(10000, TEMP_REQUEST);
  f.drain(10695);
  f.reply(22000, {1, 3, 2, 0, 0xFB, 0xF9, 0xC7});  // Raw 251, off the half-degree grid.
  CHECK(f.owner.bind(0, DeviceModel::SEN0592, 1, 9600));
  CHECK(f.sample(0, TEMPERATURE).raw.freshness == Freshness::NeverSampled);

  const auto newer = f.take(second, 45, 0, Err::OK).measurement;
  CHECK(newer.model == DeviceModel::SEN0591 && newer.rawWord == 251 && !newer.value);
  CHECK(newer.quality == MeasurementQuality::UnexpectedQuantization && newer.completedMs == 22);
  const auto older = f.take(first, 44, 0, Err::OK).measurement;
  CHECK(older.kind == TEMPERATURE && older.unit == MeasurementUnit::DegreesCelsius);
  CHECK(older.rawWord == 200 && older.value == 20 && older.completedMs == 10 && older.timeValid);
}

void shortWriteRequiresIsolation() {
  Fixture f;
  const auto shortTx = f.submit(0, DISTANCE, 50, 1);
  const auto peer = f.submit(1, DISTANCE, 51, 1);
  f.port.writeLimit = 3;
  f.send(0, {1, 3, 1});
  f.drain(1000);
  const auto failed = f.take(shortTx, 50, 1, Err::IO);
  CHECK(failed.attempts == 1 && failed.exchange.txAccepted == 3 && failed.exchange.txDrained);
  CHECK(!f.owner.recoverIsolated());
  // A partial request has no attributable reply. Bytes inside the guard are discarded.
  f.port.deliver(LATE_DISTANCE);
  CHECK(!f.owner.recover() && !f.owner.settled() && f.owner.counters().discardedBytes == 7);
  f.poll(15000);
  CHECK(f.port.writes.size() == 1 && f.owner.health(0).totalFailures == 0);
  f.port.isolationVerified = true;
  CHECK(f.owner.recoverIsolated() && f.owner.settled() && !f.owner.quarantined({1, 115200}));
  f.port.writeLimit = 8;
  f.send(151000, PEER_REQUEST);
  f.drain(151695);
  f.reply(200000, PEER_REPLY);
  f.take(peer, 51, 1, Err::OK);
  CHECK(f.owner.stats().failCount == 1 && f.owner.stats().successCount == 1);
  CHECK(f.owner.stats().timeouts == 0 && f.owner.physicalAttempts() == 2);
}

void resetWithFailedDrain() {
  Fixture f;
  const auto active = f.submit(0, DISTANCE, 60, 2);
  const auto queued = f.submit(1, DISTANCE, 61, 2);
  f.send(0, DISTANCE_REQUEST);
  f.port.drainStatus = {Err::IO, -33, "Drain failed"};
  f.poll(500);
  CHECK(f.port.transmitting && !f.owner.settled());
  f.owner.reset();
  const auto failure = f.take(active, 60, 2, Err::IO);
  CHECK(failure.exchange.status.detail == -33 && !failure.exchange.txDrained);
  CHECK(f.take(queued, 61, 2, Err::ABORTED).attempts == 0);
  CHECK(f.owner.bind(0, DeviceModel::SEN0591, 1, 115200));
  const auto next = f.submit(0, TEMPERATURE, 60, 2);
  CHECK(!f.owner.cancel(active));
  f.poll(150000);
  CHECK(!f.owner.recover() && !f.owner.recoverIsolated());
  CHECK(f.port.transmitting && f.port.writes.size() == 1 && f.port.reads == 0);
  CHECK(f.owner.health(0).totalFailures == 0 && f.owner.health(0).totalSuccess == 0);
  f.port.isolationVerified = true;
  CHECK(f.owner.recoverIsolated() && !f.port.transmitting);
  f.port.drainStatus = Ok();
  f.send(151000, TEMP_REQUEST);
  f.drain(151695);
  f.reply(165000, TEMP_20_C);
  f.take(next, 60, 2, Err::OK);
  CHECK(f.owner.health(0).totalSuccess == 1 && f.owner.health(0).totalFailures == 0);
  CHECK(f.owner.stats().failCount == 2 && f.owner.stats().successCount == 1);
  CHECK(f.owner.physicalAttempts() == 2);
}

void retireDuringReceive(bool reset) {
  Fixture f;
  const auto active = f.submit(0, DISTANCE, 70, 2);
  f.send(0, DISTANCE_REQUEST);
  f.drain(695);
  if (reset) {
    f.owner.reset();
  } else {
    f.owner.disable(0);
  }
  const auto cancelled = f.take(active, 70, 2, Err::ABORTED);
  CHECK(cancelled.exchange.txDrained && cancelled.attempts == 1);
  CHECK(f.owner.bind(0, DeviceModel::SEN0592, 1, 115200));
  const auto next = f.submit(0, TEMPERATURE, 70, 2);
  // The old UART-ready callback arrives after the binding and operation have been replaced.
  // It arrives inside the late-reply guard, so it settles the old request without publishing.
  f.port.deliver(reset ? LATE_EXCEPTION : LATE_DISTANCE);
  CHECK(f.port.writes.size() == 1 && !f.owner.settled());
  CHECK(f.sample(0, TEMPERATURE).raw.freshness == Freshness::NeverSampled);
  CHECK(!f.owner.cancel(active) && f.owner.recover());
  CHECK(f.owner.health(0).totalSuccess == 0 && f.owner.health(0).totalFailures == 0);
  f.send(151000, TEMP_REQUEST);
  f.drain(151695);
  f.reply(165000, TEMP_20_C);
  f.take(next, 70, 2, Err::OK);
  CHECK(f.owner.stats().failCount == 1 && f.owner.stats().successCount == 1);
  CHECK(f.owner.stats().exceptions == 0 && f.owner.physicalAttempts() == 2);
}
}  // namespace

int main() {
  for (auto model : {DeviceModel::SEN0591, DeviceModel::SEN0592}) {
    timeoutThenTemperature(model);
    silentTimeoutMarker(model);
  }
  wakeDrivenSettlement();
  exceptionCannotClearMarker();
  markerShapesExhausted();
  quarantineCapacity();
  markerBoundedByDeadline();
  isolationAfterSettlement();
  cancelDuringDrainAndRebind();
  cancelKeepsDeviceWindow();
  separateFramesCannotPublish();
  retainedObservationAfterRebind();
  shortWriteRequiresIsolation();
  resetWithFailedDrain();
  retireDuringReceive(false);
  retireDuringReceive(true);
}
