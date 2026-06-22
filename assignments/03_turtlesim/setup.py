from setuptools import setup

package_name = '23010749_turtle'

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
    description='Turtlesim으로 J, H, S 글자를 그리는 패키지',
    license='Apache License 2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'draw_jhs = 23010749_turtle.draw_jhs:main',
        ],
    },
)
