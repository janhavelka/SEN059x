#include "SchedulerFixture.h"

namespace {
using namespace SEN059x;
using namespace SEN059x::example;
using scheduler_test::Timeline;
using Bytes = Timeline::Bytes;

constexpr auto SESSION = 17;
constexpr auto ISOLATED = AddressPolicy::DFRobotIsolated;
constexpr auto STANDARD = AddressPolicy::StandardUnicast;

struct Transition {
  Setting setting;
  SettingValue desired;
  Endpoint from, to;
  std::uint16_t oldWord;
  Bytes seedRequest, oldReply, write, verification, newReply;
  Bytes temperatureRequest, temperatureReply;
};

// DFRobot tables 1/2, Chinese examples 4-6 and operations.csv. Extended-address
// requests and their CRCs are independent synthetic cases at the policy boundaries.
const Bytes TEMP_REQUEST{1, 3, 1, 2, 0, 1, 0x24, 0x36};
const Bytes TEMP_REPLY{1, 3, 2, 1, 0x2C, 0xB8, 0x09};
const Bytes ADDRESS_REQUEST{1, 3, 2, 0, 0, 1, 0x85, 0xB2};
const Bytes WORD_ONE{1, 3, 2, 0, 1, 0x79, 0x84};
const Bytes BAUD_REQUEST{1, 3, 2, 1, 0, 1, 0xD4, 0x72};
const Bytes MARKER_REQUEST{1, 3, 1, 1, 0, 2, 0x94, 0x37};
const Transition ADDRESS{Setting::Address,
                         {SettingUnit::Address, 5},
                         {1, 115200},
                         {5, 115200},
                         1,
                         ADDRESS_REQUEST,
                         WORD_ONE,
                         {1, 6, 2, 0, 0, 5, 0x48, 0x71},
                         {5, 3, 2, 0, 0, 1, 0x84, 0x36},
                         {5, 3, 2, 0, 5, 0x89, 0x87},
                         {5, 3, 1, 2, 0, 1, 0x25, 0xB2},
                         {5, 3, 2, 1, 0x2C, 0x49, 0xC9}};
const Transition BAUD{Setting::Baud,
                      {SettingUnit::BaudCode, 3},
                      {1, 115200},
                      {1, 9600},
                      9,
                      BAUD_REQUEST,
                      {1, 3, 2, 0, 9, 0x78, 0x42},
                      {1, 6, 2, 1, 0, 3, 0x99, 0xB3},
                      BAUD_REQUEST,
                      {1, 3, 2, 0, 3, 0xF8, 0x45},
                      TEMP_REQUEST,
                      TEMP_REPLY};
const Transition EXTEND{Setting::Address,
                        {SettingUnit::Address, 248},
                        {247, 115200},
                        {248, 115200},
                        247,
                        {247, 3, 2, 0, 0, 1, 0x91, 0x24},
                        {247, 3, 2, 0, 247, 0x31, 0xD7},
                        {247, 6, 2, 0, 0, 248, 0x9D, 0x66},
                        {248, 3, 2, 0, 0, 1, 0x91, 0xDB},
                        {248, 3, 2, 0, 248, 0x25, 0xD2},
                        {248, 3, 1, 2, 0, 1, 0x30, 0x5F},
                        {248, 3, 2, 1, 0x2C, 0x24, 0x1D}};
const Transition RESTORE{Setting::Address,
                         {SettingUnit::Address, 1},
                         {254, 115200},
                         {1, 115200},
                         254,
                         {254, 3, 2, 0, 0, 1, 0x91, 0xBD},
                         {254, 3, 2, 0, 254, 0x2D, 0xD0},
                         {254, 6, 2, 0, 0, 1, 0x5D, 0xBD},
                         ADDRESS_REQUEST,
                         WORD_ONE,
                         TEMP_REQUEST,
                         TEMP_REPLY};

DeviceModel otherModel(DeviceModel model) {
  return model == DeviceModel::SEN0591 ? DeviceModel::SEN0592 : DeviceModel::SEN0591;
}

ScheduledResult read(Timeline& t, std::size_t slot, Setting setting, const Bytes& request,
                     const Bytes& reply, std::uint32_t baud = 115200,
                     std::optional<Endpoint> at = std::nullopt) {
  const auto start = t.port.time;
  std::uint64_t ticket = 0;
  CHECK(t.owner.submitSettingRead(slot, setting, 90, 1, start + 100000, ticket, at));
  t.send(start, request, baud);
  t.drain(start + 10000);
  t.reply(start + 20000, reply);
  const auto result = t.collect(ticket);
  CHECK(result.status && result.settingObservation && result.attempts == 1);
  return result;
}

void seed(Timeline& t, DeviceModel model, const Transition& entry,
          AddressPolicy policy = STANDARD) {
  CHECK(t.owner.bind(0, model, entry.from.address, entry.from.bps, policy));
  const auto result = read(t, 0, entry.setting, entry.seedRequest, entry.oldReply, entry.from.bps);
  CHECK(result.settingObservation->value.rawWord == entry.oldWord && t.owner.endpointTrusted(0));
}

// A rate change holds the wire for BAUD_SWITCH_HOLDOFF_US between its ACK and readback.
std::uint64_t holdoff(const Transition& entry) {
  return entry.from.bps != entry.to.bps ? BAUD_SWITCH_HOLDOFF_US : 0;
}

std::uint64_t confirm(Timeline& t, const Transition& entry) {
  std::uint64_t ticket = 0;
  CHECK(t.owner.grantIsolatedMaintenance(0, SESSION));
  CHECK(t.owner.submitWrite(0, entry.setting, entry.desired, SESSION, 91, 2,
                            t.port.time + 100000 + holdoff(entry), ticket));
  return ticket;
}

void historical(Timeline& t, const Transition& entry, std::uint32_t seedMs) {
  const auto old = t.owner.settingSnapshot(0, entry.setting);
  const auto current = t.owner.endpoint(0);
  const auto candidate = t.owner.possibleEndpoint(0);
  CHECK(current && current->address == entry.from.address && current->bps == entry.from.bps);
  CHECK(candidate && candidate->address == entry.to.address && candidate->bps == entry.to.bps);
  CHECK(!t.owner.endpointTrusted(0) && !old.trusted && old.observed);
  CHECK(old.observed->value.rawWord == entry.oldWord && old.observed->completedMs == seedMs);
  CHECK(old.observed->endpoint.address == entry.from.address &&
        old.observed->endpoint.bps == entry.from.bps);
}

void refused(Timeline& t, Setting setting, SettingValue value, Err expected) {
  const auto writes = t.port.writes.size();
  const auto reads = t.port.reads;
  std::uint64_t ticket = 999;
  const auto status =
      t.owner.submitWrite(0, setting, value, SESSION, 91, 2, t.port.time + 100000, ticket);
  CHECK(status.code == expected);
  t.poll(t.port.time);
  CHECK(ticket == 999 && t.port.writes.size() == writes && t.port.reads == reads);
}

void changeEndpoint(DeviceModel model, const Transition& entry, AddressPolicy policy) {
  Timeline t;
  seed(t, model, entry, policy);
  CHECK(t.owner.bind(1, otherModel(model), 2, 115200));
  read(t, 1, Setting::Address, {2, 3, 2, 0, 0, 1, 0x85, 0x81}, {2, 3, 2, 0, 2, 0x7D, 0x85});
  CHECK(t.owner.grantIsolatedMaintenance(0, SESSION));
  if (entry.setting == Setting::Address) {
    refused(t, entry.setting, {SettingUnit::Address, 2}, Err::BUS_BUSY);
    refused(t, entry.setting, {SettingUnit::Address, 0}, Err::ILLEGAL_VALUE);
    refused(t, entry.setting, {SettingUnit::Address, 255}, Err::ILLEGAL_VALUE);
  } else {
    t.port.unsupportedBaud = entry.to.bps;
    refused(t, entry.setting, entry.desired, Err::UNSUPPORTED);
    t.port.unsupportedBaud = 0;
  }
  const auto start = t.port.time;
  ConfigurationOperation plan;
  CHECK(t.owner.previewWrite(0, entry.setting, entry.desired, plan));
  CHECK(plan.before.trusted && plan.before.observed &&
        plan.before.observed->value.rawWord == entry.oldWord);
  CHECK(t.port.writes.size() == 2 && t.port.reads == 2);
  std::uint64_t ticket = 0;
  // Static rejection preserved this grant.
  const auto hold = holdoff(entry);
  CHECK(t.owner.submitWrite(0, entry.setting, entry.desired, SESSION, 91, 2, start + 100000 + hold,
                            ticket));
  CHECK(t.owner.bind(2, otherModel(model), entry.to.address, entry.to.bps, policy).code ==
        Err::BUS_BUSY);
  const auto queued = t.submit(0, MeasurementKind::Temperature, 97, 0, start + 100000 + hold);
  t.send(start, entry.write, entry.from.bps);
  historical(t, entry, 20);
  t.drain(start + 1000);
  t.reply(start + 5000, entry.write);  // The simulated device ACKs on the old link.
  historical(t, entry, 20);
  if (hold) {
    // DE stays in receive on the old rate until the holdoff ends.
    t.poll(start + 5000 + hold - 1);
    CHECK(t.port.writes.size() == 3 && !t.port.transmitting && t.port.baud == entry.from.bps);
    CHECK(!t.owner.settled() && t.owner.activity().phase == OwnerPhase::Active);
  }
  t.send(start + 5000 + hold, entry.verification, entry.to.bps);
  t.drain(start + 15000 + hold);
  // A maintenance declaration made while this endpoint is still unconfirmed cannot authorize
  // a later write after readback identifies the responding endpoint.
  CHECK(t.owner.grantIsolatedMaintenance(0, SESSION));
  t.reply(start + 25000 + hold, entry.newReply);
  CHECK(t.owner.endpointTrusted(0));
  const auto current = t.owner.endpoint(0);
  CHECK(current && current->address == entry.to.address && current->bps == entry.to.bps);
  CHECK(!t.owner.possibleEndpoint(0));
  const auto now = t.owner.settingSnapshot(0, entry.setting);
  CHECK(now.trusted && now.observed && now.observed->value.rawWord == entry.desired.word);
  CHECK(now.observed->endpoint.address == entry.to.address &&
        now.observed->endpoint.bps == entry.to.bps);
  CHECK(now.observed->completedMs == 65 + hold / 1000 && t.owner.settled());
  t.poll(t.port.time);
  const auto stale = t.collect(queued);
  CHECK(stale.status.code == Err::ABORTED && stale.attempts == 0);
  refused(t, entry.setting, entry.desired, Err::DISALLOWED);

  // A normal measurement must now go to the verified endpoint and publish on this binding.
  const auto next = t.submit(0, MeasurementKind::Temperature, 92, 0);
  t.send(t.port.time, entry.temperatureRequest, entry.to.bps);
  t.drain(t.port.time + 10000);
  t.reply(t.port.time + 50000, entry.temperatureReply);
  const auto temperature = t.collect(next);
  CHECK(temperature.status && temperature.measurement.model == model &&
        temperature.measurement.address == entry.to.address && temperature.measurement.value == 30);
  const auto peer = t.owner.settingSnapshot(1, Setting::Address);
  CHECK(t.owner.endpointTrusted(1) && peer.trusted && peer.observed);
  CHECK(peer.observed->value.rawWord == 2 && peer.observed->completedMs == 40);
  CHECK(t.owner.health(1).totalSuccess == 1 && t.owner.health(1).totalFailures == 0);
  CHECK(t.owner.stats().retryCount == 0 && t.port.writes.size() == 5);

  const auto result = t.collect(ticket);
  CHECK(result.status && result.attempts == 2 && result.write);
  const auto& op = *result.write;
  CHECK(op.original.address == entry.from.address && op.original.bps == entry.from.bps);
  CHECK(op.intended.address == entry.to.address && op.intended.bps == entry.to.bps);
  CHECK(op.before.trusted && op.before.observed && op.before.observed->completedMs == 20);
  CHECK(op.tx == TxProgress::Complete && op.txStatus && op.txStatus->ok());
  CHECK(op.ackStatus && op.ackStatus->ok() && op.ackOrigin == AckOrigin::Device);
  CHECK(op.verified && op.primary && op.primary->ok() && op.cleanup && op.cleanup->ok());
  CHECK(op.readStatus && op.readStatus->ok() && op.readback &&
        op.readback->completedMs == 65 + hold / 1000);
  CHECK(op.readback->value.rawWord == entry.desired.word &&
        op.readback->value.setting == entry.setting);
}

void standardPolicy(DeviceModel model) {
  Timeline t;
  CHECK(!t.owner.bind(0, model, 254, 115200));
  seed(t, model, EXTEND);
  CHECK(t.owner.grantIsolatedMaintenance(0, SESSION));
  refused(t, EXTEND.setting, EXTEND.desired, Err::DISALLOWED);
  CHECK(t.owner.endpointTrusted(0) && t.owner.settingSnapshot(0, EXTEND.setting).trusted);
}

void lostAddressAck(DeviceModel model) {
  Timeline t;
  seed(t, model, ADDRESS);
  const auto original = confirm(t, ADDRESS);
  t.send(20000, ADDRESS.write);
  t.drain(21000);
  t.poll(120000);
  CHECK(!t.owner.settled());
  historical(t, ADDRESS, 20);
  t.port.deliver(ADDRESS.write, AckOrigin::LocalEcho);
  CHECK(!t.owner.recover() && !t.owner.recoverIsolated());
  t.port.isolationVerified = true;
  CHECK(t.owner.recoverIsolated());
  CHECK(t.poll(125000) == UINT64_MAX && t.port.writes.size() == 2);
  historical(t, ADDRESS, 20);
  CHECK(t.owner.bind(1, otherModel(model), ADDRESS.to.address, 115200).code == Err::BUS_BUSY);
  std::uint64_t refusedTicket = 999;
  CHECK(!t.owner.submitSettingRead(0, Setting::Address, 93, 0, 225000, refusedTicket,
                                   Endpoint{6, 115200}));
  CHECK(refusedTicket == 999 && t.port.writes.size() == 2);
  const auto fresh = read(t, 0, Setting::Address, ADDRESS.verification, ADDRESS.newReply,
                          ADDRESS.to.bps, ADDRESS.to);
  CHECK(fresh.settingObservation->completedMs == 145 &&
        fresh.settingObservation->value.rawWord == 5);
  CHECK(t.owner.endpointTrusted(0) && t.owner.settingSnapshot(0, Setting::Address).trusted);
  CHECK(t.owner.endpoint(0) && t.owner.endpoint(0)->address == 5 && !t.owner.possibleEndpoint(0));
  const auto result = t.collect(original);
  CHECK(!result.status && result.attempts == 1 && result.write && !result.write->verified);
  CHECK(result.write->tx == TxProgress::Complete && result.write->ackStatus &&
        result.write->ackStatus->code == Err::TIMEOUT && !result.write->readback);
  CHECK(result.write->primary && !result.write->primary->ok() && result.write->cleanup &&
        result.write->cleanup->code == Err::BUS_BUSY && result.completedUs == 120000);
  CHECK(t.port.writes.size() == 3 && t.owner.stats().retryCount == 0);
}

void mismatch(DeviceModel model) {
  Timeline t;
  seed(t, model, BAUD);
  const auto ticket = confirm(t, BAUD);
  t.send(20000, BAUD.write);
  t.drain(21000);
  t.reply(25000, BAUD.write);
  t.send(125000, BAUD.verification, 9600);
  t.drain(135000);
  t.reply(155000, BAUD.oldReply);  // Device answers at 9600 but reports code 9.
  const auto result = t.collect(ticket);
  CHECK(result.status.code == Err::CONFIG_MISMATCH && result.status.detail == 9 && result.write);
  const auto& op = *result.write;
  CHECK(!op.verified && op.readStatus && op.readStatus->ok() && op.readback);
  CHECK(op.primary && op.primary->code == Err::CONFIG_MISMATCH && op.cleanup && op.cleanup->ok());
  CHECK(op.readback->endpoint.bps == 9600 && op.readback->value.rawWord == 9);
  const auto observed = t.owner.settingSnapshot(0, Setting::Baud);
  CHECK(observed.trusted && observed.observed && observed.observed->completedMs == 155);
  CHECK(t.owner.endpointTrusted(0) && t.owner.settled() && t.port.writes.size() == 3);
}

void wrongEcho(DeviceModel model) {
  Timeline t;
  seed(t, model, ADDRESS);
  const auto ticket = confirm(t, ADDRESS);
  t.send(20000, ADDRESS.write);
  t.drain(21000);
  t.reply(25000, {1, 6, 2, 0, 0, 6, 0x08, 0x70});  // Good CRC, wrong echoed word.
  const auto result = t.collect(ticket);
  CHECK(!result.status && result.attempts == 1 && result.write);
  CHECK(result.write->ackStatus && result.write->ackStatus->code == Err::FRAME_ERROR);
  CHECK(result.write->ackError == WriteResponseError::VALUE_MISMATCH && !result.write->readback);
  historical(t, ADDRESS, 20);
  CHECK(!t.owner.settled() && t.port.writes.size() == 2 && t.owner.stats().retryCount == 0);
}

void writeExpiresBeforeTx(DeviceModel model, WriteScope scope) {
  Timeline t;
  seed(t, model, BAUD, scope == WriteScope::VendorSendOnly ? ISOLATED : STANDARD);
  CHECK(t.owner.bind(1, otherModel(model), 2, 115200));
  CHECK(t.owner.grantIsolatedMaintenance(0, SESSION));
  std::uint64_t write = 0;
  CHECK(t.owner.submitWrite(0, BAUD.setting, BAUD.desired, SESSION, 91, 2, 25000, write, scope));
  t.poll(25000);  // First service after admission, exactly at the exclusive deadline.
  CHECK(t.owner.settled() && !t.port.transmitting && t.port.baud == BAUD.from.bps);
  CHECK(t.port.writes.size() == 1 && t.port.reads == 1 && t.owner.physicalAttempts() == 1);
  CHECK(t.owner.endpointTrusted(0) && !t.owner.possibleEndpoint(0));
  const auto state = t.owner.settingSnapshot(0, BAUD.setting);
  CHECK(state.trusted && state.observed && state.observed->value.rawWord == BAUD.oldWord &&
        state.observed->completedMs == 20);
  refused(t, BAUD.setting, BAUD.desired, Err::DISALLOWED);  // Admission consumed the grant.

  read(t, 1, Setting::Address, {2, 3, 2, 0, 0, 1, 0x85, 0x81}, {2, 3, 2, 0, 2, 0x7D, 0x85});
  const auto result = t.collect(write);
  CHECK(result.queueExpired && result.status.code == Err::TIMEOUT && result.completedUs == 25000);
  CHECK(result.attempts == 0 && result.exchange.txAccepted == 0 && result.write);
  const auto& op = *result.write;
  CHECK(op.scope == scope && op.tx == TxProgress::Zero && op.txStatus &&
        op.txStatus->code == Err::TIMEOUT && op.primary && op.primary->code == Err::TIMEOUT);
  CHECK(op.cleanup && op.cleanup->ok() && !op.ackStatus && !op.readStatus && !op.verified);
  CHECK(t.owner.health(0).totalSuccess == 1 && t.owner.health(0).totalFailures == 0);
  CHECK(t.port.writes.size() == 2 && t.owner.stats().timeouts == 0 &&
        t.owner.stats().failCount == 1 && t.owner.stats().successCount == 2);
}

void silentNewBaud(DeviceModel model) {
  Timeline t;
  seed(t, model, BAUD);
  CHECK(t.owner.bind(1, otherModel(model), 2, 115200));
  const auto ticket = confirm(t, BAUD);
  t.send(20000, BAUD.write);
  std::uint64_t peerTicket = 0;
  CHECK(t.owner.submitSettingRead(1, Setting::Address, 92, 0, 350000, peerTicket));
  t.drain(21000);
  t.reply(25000, BAUD.write);
  t.send(125000, BAUD.verification, 9600);
  t.drain(135000);
  t.poll(220000);
  historical(t, BAUD, 20);
  // Guard: 20 ms owner gap, a 7-byte reply and one closure, all at 9600 baud.
  CHECK(t.owner.guardUntilUs() == 220000u + RETIRED_GUARD_US + 7292u + 3646u);
  CHECK(!t.owner.settled() && !t.owner.recover());
  t.poll(250000);  // The peer still has time, but the guard keeps the wire reserved.
  ScheduledResult pending;
  CHECK(!t.owner.take(peerTicket, pending));
  CHECK(!t.owner.settingSnapshot(1, Setting::Address).observed);
  CHECK(t.port.baud == 9600 && t.port.writes.size() == 3 && t.owner.physicalAttempts() == 3);
  CHECK(t.owner.stats().successCount == 1 && t.owner.stats().failCount == 1);

  // A late attributable reply settles the wire but never confirms the setting.
  t.port.deliver(BAUD.newReply);
  CHECK(t.owner.recover() && !t.owner.quarantined({1, 9600}));
  historical(t, BAUD, 20);
  CHECK(t.port.writes.size() == 3);
  t.send(250000, {2, 3, 2, 0, 0, 1, 0x85, 0x81});
  t.drain(251000);
  t.reply(255000, {2, 3, 2, 0, 2, 0x7D, 0x85});
  const auto peer = t.collect(peerTicket);
  CHECK(peer.status && peer.attempts == 1 && peer.settingObservation);
  const auto& observation = *peer.settingObservation;
  CHECK(observation.value.model == otherModel(model) &&
        observation.value.setting == Setting::Address);
  CHECK(observation.value.rawWord == 2 && observation.endpoint.address == 2 &&
        observation.endpoint.bps == 115200 && observation.completedMs == 255);
  CHECK(t.owner.endpointTrusted(1) && t.owner.health(1).totalSuccess == 1);
  historical(t, BAUD, 20);

  const auto result = t.collect(ticket);
  CHECK(result.status.code == Err::LINK_LOST && result.write && result.attempts == 2 &&
        result.completedUs == 220000);
  const auto& op = *result.write;
  CHECK(op.tx == TxProgress::Complete && op.ackOrigin == AckOrigin::Device && op.ackStatus &&
        op.ackStatus->ok());
  CHECK(op.readStatus && op.readStatus->code == Err::TIMEOUT && !op.verified && !op.readback);
  CHECK(op.primary && op.primary->code == Err::LINK_LOST && op.cleanup &&
        op.cleanup->code == Err::BUS_BUSY);
  t.poll(300000);
  CHECK(t.owner.settled() && t.port.writes.size() == 4 && t.owner.physicalAttempts() == 4);
  const auto& stats = t.owner.stats();
  CHECK(stats.successCount == 2 && stats.failCount == 1 && stats.timeouts == 1 &&
        stats.retryCount == 0);
}

// Silence through the guard settles the wire and quarantines the new-rate endpoint. Only an
// explicit addressed read at a candidate endpoint resolves trust, after the owner's marker.
void silentNewBaudQuarantine(DeviceModel model) {
  Timeline t;
  seed(t, model, BAUD);
  const auto ticket = confirm(t, BAUD);
  t.send(20000, BAUD.write);
  t.drain(21000);
  t.reply(25000, BAUD.write);
  t.send(125000, BAUD.verification, 9600);
  t.drain(135000);
  t.poll(220000);
  const auto guardEnd = *t.owner.guardUntilUs();
  t.poll(guardEnd);
  CHECK(t.owner.settled() && t.owner.quarantined({1, 9600}) && !t.owner.quarantined({1, 115200}));
  historical(t, BAUD, 20);
  CHECK(t.collect(ticket).status.code == Err::LINK_LOST);
  std::uint64_t read = 0;
  CHECK(t.owner.submitSettingRead(0, BAUD.setting, 95, 0, guardEnd + 1000000, read, BAUD.to));
  t.send(guardEnd + 1000, MARKER_REQUEST, 9600);  // Marker before the read.
  historical(t, BAUD, 20);                        // The marker itself is not setting evidence.
  t.drain(guardEnd + 11000);
  t.reply(guardEnd + 150000, {1, 3, 4, 2, 0xEF, 0, 0xFA, 0x4A, 0x3D});
  CHECK(!t.owner.quarantined({1, 9600}));
  historical(t, BAUD, 20);
  t.send(guardEnd + 150000, BAUD.verification, 9600);
  t.drain(guardEnd + 160000);
  t.reply(guardEnd + 180000, BAUD.newReply);
  const auto result = t.collect(read);
  CHECK(result.status && result.attempts == 1 && result.settingObservation);
  CHECK(t.owner.endpointTrusted(0) && !t.owner.possibleEndpoint(0));
  CHECK(t.owner.health(0).totalFailures == 1 && t.owner.counters().markers == 1);
}

// Cancellation inside the holdoff ends the write once. The ACK was consumed, so the wire
// settles at once, the readback never starts and the endpoint stays uncertain.
void cancelDuringHoldoff(DeviceModel model) {
  Timeline t;
  seed(t, model, BAUD);
  const auto ticket = confirm(t, BAUD);
  t.send(20000, BAUD.write);
  t.drain(21000);
  t.reply(25000, BAUD.write);
  t.poll(60000);
  CHECK(!t.owner.settled() && t.port.writes.size() == 2);
  CHECK(t.owner.cancel(ticket) && !t.owner.cancel(ticket));
  CHECK(t.owner.settled() && t.port.baud == 115200 && !t.port.transmitting);
  const auto result = t.collect(ticket);
  CHECK(result.status.code == Err::ABORTED && result.write && result.attempts == 1);
  CHECK(result.write->ackStatus && result.write->ackStatus->ok() && !result.write->readStatus &&
        !result.write->readback && !result.write->verified);
  historical(t, BAUD, 20);
  t.poll(200000);
  CHECK(t.port.writes.size() == 2 && !t.owner.quarantined({1, 9600}) &&
        !t.owner.quarantined({1, 115200}));
}

// A successful read after expiry leaves the old slot occupied. It must not consume any
// of the following threshold write's ordinary FC06 + FC03 budget.
void expiredThresholdVerification(DeviceModel model, bool exhaustMarkers) {
  Timeline t;
  constexpr Endpoint at{1, 115200};
  constexpr auto setting = Setting::SwitchThreshold;
  constexpr SettingValue desired{SettingUnit::Millimetres, 750};
  const Bytes request{1, 3, 2, 6, 0, 1, 0x65, 0xB3};
  const Bytes write{1, 6, 2, 6, 2, 0xEE, 0xE9, 0x5F};
  CHECK(t.owner.bind(0, model, at.address, at.bps));
  const auto silentRead = [&](const Bytes& expected, Err outcome) {
    const auto start = t.port.time;
    std::uint64_t ticket = 0;
    CHECK(t.owner.submitSettingRead(0, setting, 90, 1, start + 100000, ticket));
    t.send(start, expected);
    t.drain(start + 695);
    t.poll(start + 100000);
    CHECK(t.collect(ticket).status.code == outcome && t.owner.guardUntilUs());
    t.poll(*t.owner.guardUntilUs());
    CHECK(t.owner.settled() && t.owner.quarantined(at));
  };
  silentRead(request, Err::TIMEOUT);
  if (exhaustMarkers) {
    silentRead(MARKER_REQUEST, Err::LINK_LOST);
    silentRead({1, 3, 1, 0, 0, 3, 0x04, 0x37}, Err::LINK_LOST);
    CHECK(t.owner.counters().markers == 2 && t.owner.attributionBudgetUs(0) == 0);
  }
  const auto expiry = t.port.time + 1000000;  // One second from the last guard settlement.
  t.poll(expiry - 1);
  CHECK(t.owner.quarantined(at));
  t.poll(expiry);
  CHECK(!t.owner.quarantined(at) && t.owner.attributionBudgetUs(0) == 0);
  for (const auto& entry : t.owner.quarantine()) {
    CHECK(!entry);
  }

  read(t, 0, setting, request, {1, 3, 2, 0, 100, 0xB9, 0xAF});
  const auto before = t.port.writes.size();
  const auto markers = t.owner.counters().markers;
  ConfigurationOperation plan;
  CHECK(t.owner.previewWrite(0, setting, desired, plan));
  CHECK(plan.before.trusted && plan.before.observed && plan.before.observed->value.rawWord == 100);
  CHECK(t.port.writes.size() == before);
  const auto start = t.port.time;
  std::uint64_t ticket = 0;
  CHECK(t.owner.grantIsolatedMaintenance(0, SESSION));
  CHECK(t.owner.submitWrite(0, setting, desired, SESSION, 91, 2, start + 108393, ticket));
  t.send(start, write);
  t.drain(start + 695);
  t.reply(start + 5000, write);
  t.send(start + 5000, request);
  t.drain(start + 5695);
  t.reply(start + 35000, {1, 3, 2, 2, 0xEE, 0x39, 0x68});
  const auto result = t.collect(ticket);
  CHECK(result.status && result.completedUs == start + 35000 && result.attempts == 2);
  CHECK(result.write && result.write->ackStatus && result.write->ackStatus->ok());
  CHECK(result.write->verified && result.write->readback &&
        result.write->readback->value.rawWord == 750);
  CHECK(t.owner.counters().markers == markers && t.port.writes.size() == before + 2);
}

enum class BaudVerification { Live, ExpiresDuringHoldoff, MissingReadback };

// Evaluate the intended endpoint's quarantine at verification, after the holdoff.
void quarantinedVerification(DeviceModel model, BaudVerification scenario) {
  Timeline t;
  CHECK(t.owner.bind(0, model, 1, 9600));
  std::uint64_t probe = 0;
  CHECK(t.owner.submitSettingRead(0, Setting::Baud, 90, 1, 100000, probe));
  t.send(0, BAUD.seedRequest, 9600);
  t.drain(9000);
  t.poll(100000);
  t.poll(*t.owner.guardUntilUs());
  CHECK(t.owner.settled() && t.owner.quarantined(BAUD.to));
  CHECK(t.collect(probe).status.code == Err::TIMEOUT);
  const bool expires = scenario == BaudVerification::ExpiresDuringHoldoff;
  if (expires) {
    // The seed takes 20 ms, leaving 55 ms of quarantine when the write starts.
    t.poll(t.port.time + 1000000 - 75000);
  }
  seed(t, model, BAUD);
  CHECK(t.owner.attributionBudgetUs(0) == 0 && t.owner.attributionBudgetUs(0, BAUD.to) > 0);
  const auto start = t.port.time;
  const auto deadline = start + 200000 + t.owner.attributionBudgetUs(0, BAUD.to);
  std::uint64_t ticket = 0;
  CHECK(t.owner.grantIsolatedMaintenance(0, SESSION));
  CHECK(t.owner.submitWrite(0, BAUD.setting, BAUD.desired, SESSION, 91, 2, deadline, ticket));
  t.send(start, BAUD.write);
  t.drain(start + 1000);
  t.reply(start + 5000, BAUD.write);
  CHECK(t.owner.quarantined(BAUD.to));
  auto verifyAt = start + 5000 + 100000;  // ACK followed by the 100 ms holdoff.
  t.poll(verifyAt - 1);
  CHECK(t.owner.quarantined(BAUD.to) == !expires && t.port.writes.size() == 3);
  if (!expires) {
    t.send(verifyAt, MARKER_REQUEST, 9600);
    t.drain(verifyAt + 10000);
    t.reply(verifyAt + 130000, {1, 3, 4, 2, 0xEF, 0, 0xFA, 0x4A, 0x3D});
    verifyAt += 130000;
  }
  CHECK(!t.owner.quarantined(BAUD.to) && !t.owner.endpointTrusted(0));
  t.send(verifyAt, BAUD.verification, 9600);
  t.drain(verifyAt + 10000);
  CHECK(t.owner.counters().markers == (expires ? 0u : 1u));
  if (scenario == BaudVerification::MissingReadback) {
    t.poll(deadline);
    const auto result = t.collect(ticket);
    CHECK(result.status.code == Err::LINK_LOST && result.write && !result.write->verified);
    CHECK(result.write->ackStatus && result.write->ackStatus->ok() && !result.write->readback);
    CHECK(result.write->readStatus && result.write->readStatus->code == Err::TIMEOUT);
    historical(t, BAUD, static_cast<std::uint32_t>(start / 1000));
    return;
  }
  t.reply(verifyAt + 30000, BAUD.newReply);
  const auto result = t.collect(ticket);
  CHECK(result.status && result.attempts == 2 && result.write && result.write->verified);
  CHECK(t.owner.endpointTrusted(0) && result.write->ackStatus && result.write->ackStatus->ok());
  // The new endpoint's health record counts the verification only, never the marker.
  CHECK(t.owner.health(0).totalSuccess == 1 && t.port.writes.size() == (expires ? 4u : 5u));
}

// A deadline inside the holdoff ends the write once with its ACK; no readback is sent.
void holdoffDeadline(DeviceModel model) {
  Timeline t;
  seed(t, model, BAUD);
  const auto start = t.port.time;
  std::uint64_t ticket = 0;
  CHECK(t.owner.grantIsolatedMaintenance(0, SESSION));
  CHECK(t.owner.submitWrite(0, BAUD.setting, BAUD.desired, SESSION, 91, 2, start + 60000, ticket));
  t.send(start, BAUD.write);
  t.drain(start + 1000);
  t.reply(start + 5000, BAUD.write);
  CHECK(t.poll(start + 5000) <= start + 60000);
  t.poll(start + 60000);
  const auto result = t.collect(ticket);
  CHECK(result.status.code == Err::TIMEOUT && result.completedUs == start + 60000);
  CHECK(result.write && result.write->ackStatus && result.write->ackStatus->ok() &&
        !result.write->readStatus && !result.write->verified);
  CHECK(t.owner.settled() && t.port.writes.size() == 2 && t.port.baud == 115200);
  historical(t, BAUD, 20);
}

void verificationConfigureFailure(DeviceModel model) {
  Timeline t;
  seed(t, model, BAUD);
  const auto ticket = confirm(t, BAUD);
  t.send(20000, BAUD.write);
  t.drain(21000);
  t.port.configureStatus = {Err::IO, 37, "Test driver could not select the new rate"};
  t.reply(25000, BAUD.write);
  t.poll(125000);  // The new rate is selected only when the holdoff ends.
  const auto result = t.collect(ticket);
  CHECK(result.status.code == Err::LINK_LOST && result.status.detail == 37 && result.write);
  const auto& op = *result.write;
  CHECK(op.ackStatus && op.ackStatus->ok() && op.readStatus && op.readStatus->code == Err::IO &&
        op.readStatus->detail == 37);
  CHECK(op.primary && op.primary->code == Err::LINK_LOST && op.cleanup && op.cleanup->ok());
  CHECK(!op.readback && !op.verified && result.attempts == 1 && t.port.baud == 115200);
  historical(t, BAUD, 20);
  CHECK(t.owner.settled() && t.port.writes.size() == 2);
}

void partialTxAndFailedDrain(DeviceModel model, bool failDrain) {
  Timeline t;
  seed(t, model, ADDRESS);
  const auto ticket = confirm(t, ADDRESS);
  t.port.writeLimit = 3;
  t.send(20000, {1, 6, 2});
  if (failDrain) {
    t.port.drainStatus = {Err::IO, 47, "Test driver drain error"};
  }
  t.poll(21000);
  const auto result = t.collect(ticket);
  CHECK(result.status.code == Err::IO && result.write && result.attempts == 1);
  CHECK(result.write->tx == TxProgress::Partial && result.write->txStatus &&
        result.write->txStatus->code == Err::IO);
  CHECK(result.write->primary && result.write->primary->detail == (failDrain ? 47 : 0));
  CHECK(result.write->cleanup && !result.write->cleanup->ok() && !result.write->readback);
  if (failDrain) {
    CHECK(result.write->cleanup->code == Err::IO && result.write->cleanup->detail == 47);
  }
  CHECK(!t.owner.recover() && !t.owner.recoverIsolated() && t.port.transmitting == failDrain);
  historical(t, ADDRESS, 20);
  t.port.isolationVerified = true;
  CHECK(t.owner.recoverIsolated() && !t.port.transmitting);
  CHECK(t.port.writes.size() == 2 && t.owner.stats().retryCount == 0);
}

void cancelVerificationAndRebind(DeviceModel model) {
  Timeline t;
  seed(t, model, ADDRESS);
  const auto old = confirm(t, ADDRESS);
  t.send(20000, ADDRESS.write);
  t.drain(21000);
  t.reply(25000, ADDRESS.write);
  t.send(25000, ADDRESS.verification);
  t.drain(26000);
  CHECK(t.owner.cancel(old));
  CHECK(t.owner.bind(0, otherModel(model), 5, 115200));
  std::uint64_t next = 0;
  CHECK(t.owner.submitSettingRead(0, Setting::Address, 94, 3, 100000, next));
  t.poll(30000);
  CHECK(!t.owner.settled() && t.port.writes.size() == 3);
  t.port.deliver(ADDRESS.newReply);
  CHECK(t.owner.recover() && !t.owner.endpointTrusted(0));
  CHECK(!t.owner.settingSnapshot(0, Setting::Address).observed &&
        t.owner.health(0).totalSuccess == 0);
  t.send(30000, ADDRESS.verification);
  t.drain(31000);
  t.reply(35000, ADDRESS.newReply);
  const auto fresh = t.collect(next);
  CHECK(fresh.settingObservation && fresh.settingObservation->value.model == otherModel(model) &&
        fresh.settingObservation->completedMs == 35);
  const auto original = t.collect(old);
  CHECK(!original.status && original.write && !original.write->verified &&
        !original.write->readback);
  CHECK(original.write->readStatus && original.write->readStatus->code == Err::ABORTED);
  CHECK(original.write->before.observed && original.write->before.observed->value.model == model);
  CHECK(t.port.writes.size() == 4 && original.attempts == 2 && t.owner.stats().retryCount == 0);
}

void measurementUnits(DeviceModel model) {
  Timeline t;
  CHECK(t.owner.bind(0, model, 1, 115200));
  const Bytes request{1, 3, 2, 9, 0, 1, 0x55, 0xB0};
  const Bytes write{1, 6, 2, 9, 0, 1, 0x99, 0xB0};
  read(t, 0, Setting::UartUnit, request, {1, 3, 2, 0, 0, 0xB8, 0x44});
  struct MeasurementCase {
    MeasurementKind kind;
    MeasurementUnit unit;
    double value;
    Bytes request, reply;
  };
  const MeasurementCase cases[]{
      {MeasurementKind::ProcessedDistance,
       MeasurementUnit::Millimetres,
       754,
       {1, 3, 1, 0, 0, 1, 0x85, 0xF6},
       {1, 3, 2, 2, 0xF2, 0x38, 0xA1}},
      {MeasurementKind::RealTimeDistance,
       MeasurementUnit::Millimetres,
       751,
       {1, 3, 1, 1, 0, 1, 0xD4, 0x36},
       {1, 3, 2, 2, 0xEF, 0xF8, 0xA8}},
      {MeasurementKind::Temperature, MeasurementUnit::DegreesCelsius, 30, TEMP_REQUEST, TEMP_REPLY},
      {MeasurementKind::EchoTime,
       MeasurementUnit::Microseconds,
       5750,
       {1, 3, 1, 0x0A, 0, 1, 0xA5, 0xF4},
       {1, 3, 2, 0x16, 0x76, 0x37, 0xC2}},
  };
  for (unsigned uartWord : {0U, 1U}) {
    if (uartWord == 1) {
      std::uint64_t ticket = 0;
      CHECK(t.owner.grantIsolatedMaintenance(0, SESSION));
      CHECK(t.owner.submitWrite(0, Setting::UartUnit, {SettingUnit::UartUnitCode, 1}, SESSION, 95,
                                1, t.port.time + 100000, ticket));
      t.send(t.port.time, write);
      t.drain(t.port.time + 1000);
      t.reply(t.port.time + 5000, write);
      t.send(t.port.time, request);
      t.drain(t.port.time + 1000);
      t.reply(t.port.time + 5000, WORD_ONE);
      const auto result = t.collect(ticket);
      CHECK(result.status && result.write && result.write->verified);
    }
    const auto setting = t.owner.settingSnapshot(0, Setting::UartUnit);
    CHECK(setting.trusted && setting.observed && setting.observed->value.rawWord == uartWord);
    for (const auto& entry : cases) {
      const auto ticket = t.submit(0, entry.kind, 96, 0, t.port.time + 1000000);
      t.send(t.port.time, entry.request);
      t.drain(t.port.time + 1000);
      t.reply(t.port.time + 400000, entry.reply);
      const auto result = t.collect(ticket);
      CHECK(result.status && result.measurement.unit == entry.unit &&
            result.measurement.value == entry.value);
    }
  }
  CHECK(t.port.writes.size() == 11 && t.owner.stats().retryCount == 0);
}
}  // namespace

int main() {
  for (auto model : {DeviceModel::SEN0591, DeviceModel::SEN0592}) {
    changeEndpoint(model, ADDRESS, STANDARD);
    changeEndpoint(model, BAUD, STANDARD);
    changeEndpoint(model, EXTEND, ISOLATED);
    changeEndpoint(model, RESTORE, ISOLATED);
    standardPolicy(model);
    lostAddressAck(model);
    mismatch(model);
    wrongEcho(model);
    writeExpiresBeforeTx(model, WriteScope::Addressed);
    writeExpiresBeforeTx(model, WriteScope::VendorSendOnly);
    silentNewBaud(model);
    silentNewBaudQuarantine(model);
    cancelDuringHoldoff(model);
    quarantinedVerification(model, BaudVerification::Live);
    quarantinedVerification(model, BaudVerification::MissingReadback);
    quarantinedVerification(model, BaudVerification::ExpiresDuringHoldoff);
    expiredThresholdVerification(model, false);
    expiredThresholdVerification(model, true);
    holdoffDeadline(model);
    verificationConfigureFailure(model);
    partialTxAndFailedDrain(model, false);
    partialTxAndFailedDrain(model, true);
    cancelVerificationAndRebind(model);
    measurementUnits(model);
  }
}
