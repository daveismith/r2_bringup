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
``drive_twist_stamper``: the scaling as a function, then the node on test-private topics.

Nothing here touches the real ``/cmd_vel_foxglove*``.
"""

import os
import signal
import subprocess
import sys
import time

from geometry_msgs.msg import Twist
from geometry_msgs.msg import TwistStamped
import pytest
import rclpy
from rclpy.executors import SingleThreadedExecutor

STARTUP_S = 30.0
PKG_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(PKG_ROOT, 'r2_bringup', 'drive_twist_stamper.py')
sys.path.insert(0, PKG_ROOT)

from r2_bringup.drive_twist_stamper import scale_command  # noqa: E402, I100
import yaml  # noqa: E402, I100


def test_scale_and_clamp():
    assert scale_command(1.0, -1.0, 0.5, 0.4) == (0.5, -0.4)
    assert scale_command(0.5, 0.0, 0.5, 0.5) == (0.25, 0.0)
    assert scale_command(7.0, -7.0, 0.5, 0.5) == (0.5, -0.5)


def test_non_finite_is_zero():
    assert scale_command(float('nan'), float('inf'), 0.5, 0.5) == (0.0, 0.0)
    assert scale_command(float('-inf'), 1.0, 0.5, 0.5) == (0.0, 0.5)


def test_negative_scale_cannot_flip_the_sign():
    assert scale_command(1.0, 1.0, -0.5, -0.5) == (0.5, 0.5)


def test_mux_puts_foxglove_below_the_joystick_on_the_stampers_topic():
    def load(name):
        with open(os.path.join(PKG_ROOT, 'config', name)) as f:
            return yaml.safe_load(f)
    topics = load('twist_mux.yaml')['twist_mux']['ros__parameters']['topics']
    stamper = load('joystick.yaml')['drive_twist_stamper']['ros__parameters']
    assert topics['foxglove']['topic'] == stamper['output_topic']
    assert topics['foxglove']['priority'] < topics['joystick']['priority']
    assert topics['foxglove']['timeout'] <= 0.5


@pytest.fixture(scope='module')
def ros_context():
    rclpy.init()
    yield
    try:
        rclpy.try_shutdown()
    except RuntimeError:   # this container's zenoh session close can time out
        pass


def test_node_stamps_scales_and_is_silent_without_input(ros_context):
    ns = 'dstest_%d' % os.getpid()
    in_topic, out_topic = '/%s/in' % ns, '/%s/out' % ns
    argv = [sys.executable, SCRIPT, '--ros-args', '-r', '__node:=%s_stamper' % ns,
            '-p', 'input_topic:=' + in_topic, '-p', 'output_topic:=' + out_topic,
            '-p', 'scale_linear_m_s:=0.5', '-p', 'scale_angular_rad_s:=0.25']
    proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            start_new_session=True)
    node = rclpy.create_node('%s_probe' % ns)
    executor = SingleThreadedExecutor()
    executor.add_node(node)
    got = []
    node.create_subscription(TwistStamped, out_topic, got.append, 10)
    pub = node.create_publisher(Twist, in_topic, 10)

    def spin(seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            executor.spin_once(timeout_sec=0.01)

    try:
        msg = Twist()
        msg.linear.x, msg.angular.z = 1.0, -3.0
        msg.linear.y = msg.angular.x = 9.0   # dropped
        end = time.monotonic() + STARTUP_S
        while not got and time.monotonic() < end:
            pub.publish(msg)
            spin(0.1)
        assert got, 'no output from the stamper'
        out = got[-1]
        assert out.twist.linear.x == pytest.approx(0.5)
        assert out.twist.angular.z == pytest.approx(-0.25)
        assert out.twist.linear.y == 0.0 and out.twist.angular.x == 0.0
        stamp = out.header.stamp.sec + out.header.stamp.nanosec * 1e-9
        assert abs(stamp - time.time()) < 5.0

        spin(0.5)          # let the last of the stream arrive
        count = len(got)
        spin(1.0)          # no input: no output (twist_mux's timeout stops the drive)
        assert len(got) == count
    finally:
        os.killpg(proc.pid, signal.SIGINT)
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
        node.destroy_node()
