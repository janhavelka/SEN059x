#include <string_view>

#include <SEN059x/Version.h>

static_assert(std::string_view{SEN059x::VERSION} == EXPECTED_VERSION);
static_assert(SEN059x::VERSION_MAJOR == EXPECTED_MAJOR);
static_assert(SEN059x::VERSION_MINOR == EXPECTED_MINOR);
static_assert(SEN059x::VERSION_PATCH == EXPECTED_PATCH);
static_assert(SEN059x::VERSION_CODE == EXPECTED_CODE && SEN059x::VERSION_INT == EXPECTED_CODE);
static_assert(std::string_view{SEN059x::GIT_COMMIT} == "unknown");
static_assert(std::string_view{SEN059x::GIT_STATUS} == "unknown");

extern "C" void app_main();

int main() {
  app_main();
}
