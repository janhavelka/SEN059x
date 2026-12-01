#include "SEN059x/Settings.h"

#include "SEN059x/ReadCodec.h"

namespace SEN059x {

std::size_t buildSettingRead(DeviceModel model, std::uint8_t address, Setting setting,
                             std::uint8_t* tx, std::size_t txCapacity, SettingRequest& out,
                             AddressPolicy addressPolicy) {
  SettingDescriptor descriptor;
  if (!settingDescriptor(model, setting, descriptor)) {
    return 0;
  }
  return buildReadRegisters(model, address, static_cast<std::uint16_t>(setting), 1, tx, txCapacity,
                            out.context_, addressPolicy);
}

Status decodeSettingResponse(const std::uint8_t* rx, std::size_t rxLength,
                             const SettingRequest& expected, SettingReadback& out,
                             ReadResponseError& error) {
  const auto& request = expected.context();
  std::uint16_t word = 0;
  const auto status = validateReadResponseExpected(rx, rxLength, request, &word, 1, error);
  if (!status) {
    return status;
  }
  const auto setting = static_cast<Setting>(request.startRegister);
  SettingDescriptor descriptor;
  const bool known = settingDescriptor(request.model, setting, descriptor) &&
                     word >= descriptor.minWord && word <= descriptor.maxWord;
  out = {request.model, request.address, setting, word, known};
  return status;
}

}  // namespace SEN059x
