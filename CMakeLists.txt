cmake_minimum_required(VERSION 3.21)
project(FusionSmoke LANGUAGES C OBJC)
if(NOT CMAKE_SYSTEM_NAME STREQUAL "iOS")
  message(FATAL_ERROR "This sample uses UIKit and requires the iOS toolchain")
endif()
add_executable(FusionSmoke MACOSX_BUNDLE main.m motion.c)
target_link_libraries(FusionSmoke PRIVATE "-framework UIKit" "-framework Foundation")
set_target_properties(FusionSmoke PROPERTIES
  MACOSX_BUNDLE_GUI_IDENTIFIER org.nxfusion.smoke
  MACOSX_BUNDLE_BUNDLE_NAME FusionSmoke
  MACOSX_BUNDLE_BUNDLE_VERSION 1
  MACOSX_BUNDLE_SHORT_VERSION_STRING 1.0
  XCODE_ATTRIBUTE_IPHONEOS_DEPLOYMENT_TARGET 15.0
  XCODE_ATTRIBUTE_TARGETED_DEVICE_FAMILY "1,2"
  XCODE_ATTRIBUTE_CLANG_ENABLE_OBJC_ARC YES)
