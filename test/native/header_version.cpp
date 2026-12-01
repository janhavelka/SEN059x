#define SEN059X_VERSION_STRING "override"
#define SEN059X_BUILD_DATE "date"
#define SEN059X_BUILD_TIME "time"
#define SEN059X_BUILD_TIMESTAMP "timestamp"
#define SEN059X_GIT_COMMIT "123abcd"
#define SEN059X_GIT_STATUS "dirty"
#define SEN059X_VERSION_FULL "full"
#include <SEN059x/Version.h>

#include <string_view>

static_assert(std::string_view{SEN059x::VERSION} == "override");
static_assert(std::string_view{SEN059x::BUILD_DATE} == "date");
static_assert(std::string_view{SEN059x::BUILD_TIME} == "time");
static_assert(std::string_view{SEN059x::BUILD_TIMESTAMP} == "timestamp");
static_assert(std::string_view{SEN059x::GIT_COMMIT} == "123abcd");
static_assert(std::string_view{SEN059x::GIT_STATUS} == "dirty");
static_assert(std::string_view{SEN059x::VERSION_FULL} == "full");
