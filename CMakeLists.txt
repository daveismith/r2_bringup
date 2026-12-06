cmake_minimum_required(VERSION 3.8)
project(r2_bringup)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# find dependencies
find_package(ament_cmake REQUIRED)
find_package(ament_cmake_python REQUIRED)
# uncomment the following section in order to fill in
# further dependencies manually.
# find_package(<dependency> REQUIRED)

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  # the following line skips the linter which checks for copyrights
  # comment the line when a copyright and license is added to all source files
  set(ament_cmake_copyright_FOUND TRUE)
  # the following line skips cpplint (only works in a git repo)
  # comment the line when this package is in a git repo and when
  # a copyright and license is added to all source files
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
  find_package(ament_cmake_pytest REQUIRED)
  ament_add_pytest_test(test_dome_arbiter test/test_dome_arbiter.py)
  ament_add_pytest_test(test_dome_twist_converter test/test_dome_twist_converter.py TIMEOUT 120)
  ament_add_pytest_test(test_drive_twist_stamper test/test_drive_twist_stamper.py TIMEOUT 120)
  ament_add_pytest_test(test_launch_arguments test/test_launch_arguments.py)
endif()

install(
  DIRECTORY config launch urdf
  DESTINATION share/${PROJECT_NAME}
)

# The arbiter module (r2_bringup.dome_arbiter) and the converter executable.
ament_python_install_package(${PROJECT_NAME})
install(
  PROGRAMS r2_bringup/dome_twist_converter.py
  DESTINATION lib/${PROJECT_NAME}
  RENAME dome_twist_converter
)
install(
  PROGRAMS r2_bringup/drive_twist_stamper.py
  DESTINATION lib/${PROJECT_NAME}
  RENAME drive_twist_stamper
)

ament_package()
