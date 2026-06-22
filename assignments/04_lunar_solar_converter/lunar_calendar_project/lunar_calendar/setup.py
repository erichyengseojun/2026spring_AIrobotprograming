from setuptools import setup

package_name = 'lunar_calendar'

setup(
    name=package_name,
    version='0.0.1',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='ericjun05',
    maintainer_email='ericjun05@sejong.ac.kr',
    description='양력-음력 변환기 ROS2 노드 패키지',
    license='Apache License 2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'date_publisher = lunar_calendar.date_publisher:main',
            'converter_server = lunar_calendar.converter_server:main',
            'convert_client = lunar_calendar.convert_client:main',
            'range_checker = lunar_calendar.range_checker:main',
        ],
    },
)
