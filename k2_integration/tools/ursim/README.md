# URSim without docker

UR's own controller software (e-Series 5.21.3, public image `universalrobots/ursim_e-series`) in a private namespace. It has
**loopback only**: it cannot reach, or be mistaken for, a real robot. No root rights needed. The image is UR's property and is
not stored in this repository.

```bash
K2=k2_integration/tools/ursim; D=../k2_integration_research/build/ursim
bash $K2/unpack.sh $D                 # once: download, check every layer's SHA-256, unpack
bash $K2/run.sh $D &                  # start; wait about 40 s
$K2/ns.sh python3 $K2/dashboard.py "power on" "sleep 5" "brake release"
$K2/ns.sh ros2 launch k2_execution robot.launch.py hardware:=ursim
```

Everything that talks to the robot is started through `ns.sh`, which enters the same network namespace.
With docker the official command is `ros2 run ur_client_library start_ursim.sh -m ur10e`.
