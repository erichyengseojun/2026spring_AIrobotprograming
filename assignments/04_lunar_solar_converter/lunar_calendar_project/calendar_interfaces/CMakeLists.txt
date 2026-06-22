cmake_minimum_required(VERSION 3.5)
project(calendar_interfaces)

find_package(ament_cmake REQUIRED)
find_package(std_msgs REQUIRED)
find_package(rosidl_default_generators REQUIRED)

# 커스텀 인터페이스 파일 등록
rosidl_generate_interfaces(${PROJECT_NAME}
  "msg/CalendarDate.msg"
  "srv/SolarToLunar.srv"
  "action/ConvertRange.action"
  DEPENDENCIES std_msgs
)

ament_package()
