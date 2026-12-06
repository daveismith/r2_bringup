#!/usr/bin/env python3
# Copyright (c) 2026
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""
Drive commands from the Foxglove Teleop panel, made ready for twist_mux.

The panel publishes a plain ``geometry_msgs/Twist``; twist_mux and the drive controller take
``TwistStamped``. This node stamps each message on arrival, keeps only ``linear.x`` and
``angular.z``, clamps each to -1..1 and multiplies it by its scale, so the panel can never
ask for more than ``scale_linear_m_s`` and ``scale_angular_rad_s``.

It keeps no state and has no timer: it publishes only when the panel does. twist_mux drops
the input when it goes quiet (its ``timeout``) and gives the joystick precedence (its
``priority``); the drive controller brakes when no command arrives.
"""

import math

from geometry_msgs.msg import Twist
from geometry_msgs.msg import TwistStamped
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node


def unit(value):
    """Clamp to -1..1; NaN and inf are 0."""
    value = float(value)
    if not math.isfinite(value):
        return 0.0
    return max(-1.0, min(1.0, value))


def scale_command(linear_x, angular_z, scale_linear, scale_angular):
    """Return ``(linear m/s, angular rad/s)`` for the panel's two values."""
    return unit(linear_x) * abs(scale_linear), unit(angular_z) * abs(scale_angular)


class DriveTwistStamper(Node):
    """Stamp, clamp and scale the Foxglove Teleop panel's drive command."""

    def __init__(self):
        super().__init__('drive_twist_stamper')
        self.declare_parameter('input_topic', 'cmd_vel_foxglove')
        self.declare_parameter('output_topic', 'cmd_vel_foxglove_stamped')
        self.declare_parameter('scale_linear_m_s', 0.5)
        self.declare_parameter('scale_angular_rad_s', 0.5)
        self.declare_parameter('frame_id', '')
        p = self.get_parameter
        self._scale_linear = float(p('scale_linear_m_s').value)
        self._scale_angular = float(p('scale_angular_rad_s').value)
        self._frame_id = p('frame_id').value
        self._publisher = self.create_publisher(TwistStamped, p('output_topic').value, 10)
        self._subscription = self.create_subscription(
            Twist, p('input_topic').value, self._on_twist, 10)
        self.get_logger().info(
            'Foxglove drive: %s (Twist, -1..1) -> %s (TwistStamped), %.2f m/s and %.2f rad/s '
            'per unit' % (p('input_topic').value, p('output_topic').value,
                          abs(self._scale_linear), abs(self._scale_angular)))

    def _on_twist(self, msg: Twist):
        out = TwistStamped()
        out.header.stamp = self.get_clock().now().to_msg()
        out.header.frame_id = self._frame_id
        out.twist.linear.x, out.twist.angular.z = scale_command(
            msg.linear.x, msg.angular.z, self._scale_linear, self._scale_angular)
        self._publisher.publish(out)


def main(args=None):
    rclpy.init(args=args)
    node = DriveTwistStamper()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
