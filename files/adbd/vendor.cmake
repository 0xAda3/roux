enable_language(C CXX)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_EXTENSIONS ON)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_EXTENSIONS ON)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

add_compile_options(-Wno-attributes)
add_compile_definitions(_FILE_OFFSET_BITS=64 _LARGEFILE64_SOURCE)

set(BUILD_SHARED_LIBS OFF)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)
set(FMT_INSTALL OFF CACHE BOOL "" FORCE)
add_subdirectory(fmtlib EXCLUDE_FROM_ALL)

find_package(PkgConfig REQUIRED)
pkg_check_modules(brotlicommon REQUIRED IMPORTED_TARGET libbrotlicommon)
pkg_check_modules(brotlidec REQUIRED IMPORTED_TARGET libbrotlidec)
pkg_check_modules(brotlienc REQUIRED IMPORTED_TARGET libbrotlienc)
pkg_check_modules(lz4 REQUIRED IMPORTED_TARGET liblz4)
pkg_check_modules(zstd REQUIRED IMPORTED_TARGET libzstd)
set(THREADS_PREFER_PTHREAD_FLAG ON)
find_package(Threads REQUIRED)

include(CheckCXXSourceCompiles)
include(CheckStructHasMember)
include(CheckSymbolExists)
check_struct_has_member("struct iocb" aio_rw_flags linux/aio_abi.h HAVE_IOCB_AIO_RW_FLAGS LANGUAGE C)
check_symbol_exists(VMADDR_CID_LOCAL "sys/socket.h;linux/vm_sockets.h" HAVE_VMADDR_CID_LOCAL)
check_cxx_source_compiles("#include <atomic>
#include <cstdint>
std::atomic<uint64_t> v;
int main() { return static_cast<int>(v.fetch_add(1)); }" HAVE_ATOMIC64_INLINE)

include(CMakeLists.adbd-daemon.txt)
if(NOT HAVE_IOCB_AIO_RW_FLAGS)
	target_compile_definitions(adbd PRIVATE aio_rw_flags=aio_reserved1)
endif()
if(NOT HAVE_VMADDR_CID_LOCAL)
	target_compile_definitions(adbd PRIVATE VMADDR_CID_LOCAL=1)
endif()
if(NOT HAVE_ATOMIC64_INLINE)
	target_link_libraries(adbd PRIVATE atomic)
endif()
install(TARGETS adbd DESTINATION bin)
