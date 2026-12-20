# Opt-in CMake toolchain for the Kindle Keyboard 3 legacy toolchain.
# Use tools/build-k3.sh for the canonical build plus required ELF validation.
set(CMAKE_SYSTEM_NAME Linux)
set(CMAKE_SYSTEM_PROCESSOR armv6)
if(DEFINED ENV{K3_CC} AND NOT "$ENV{K3_CC}" STREQUAL "")
  set(CMAKE_C_COMPILER "$ENV{K3_CC}" CACHE FILEPATH "K3 C compiler")
else()
  set(CMAKE_C_COMPILER arm-kindle-linux-gnueabi-gcc CACHE FILEPATH "K3 C compiler")
endif()
set(CMAKE_C_FLAGS_INIT "-march=armv6 -marm -mfloat-abi=soft")
set(CMAKE_EXE_LINKER_FLAGS_INIT "-static")
