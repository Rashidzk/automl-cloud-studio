# Deployment and migration

Tested coursework environments: Ubuntu 24.04 on Linux/amd64 VMs. Install Docker using your platform's supported instructions, then allow SSH only from trusted sources using the cloud firewall/security group. Do not open the application port publicly. Obtain a VM address and SSH credentials through your cloud account; placeholders below are not real credentials.

## Yandex Cloud

Copy or clone the repository onto the VM. From its root, build and run the image as shown in the README (prefix Docker commands with `sudo` if needed). Verify on the VM:

```bash
curl -f http://127.0.0.1:8000/health
docker ps
docker image inspect automl-cloud-studio:1.1 --format '{{.Id}}'
```

On your workstation, keep this tunnel running in a separate terminal:

```bash
ssh -N -o ExitOnForwardFailure=yes -L 8000:127.0.0.1:8000 ubuntu@YANDEX_VM_IP
```

Visit `http://localhost:8000`.

## Transfer the existing image to OpenStack

On the Yandex VM:

```bash
docker save automl-cloud-studio:1.1 | gzip > automl-cloud-studio-1.1.tar.gz
sha256sum automl-cloud-studio-1.1.tar.gz > automl-cloud-studio-1.1.tar.gz.sha256
```

Copy both files to your workstation, then to the OpenStack VM, using SCP with your own host addresses. On OpenStack:

```bash
sha256sum -c automl-cloud-studio-1.1.tar.gz.sha256
gzip -dc automl-cloud-studio-1.1.tar.gz | docker load
docker image inspect automl-cloud-studio:1.1 --format '{{.Id}}'
docker run -d --name automl-studio --restart unless-stopped --cpus=4 --memory=6g -p 127.0.0.1:8001:8000 -v automl-studio-artifacts:/app/artifacts automl-cloud-studio:1.1
curl -f http://127.0.0.1:8001/health
```

Compare image IDs on both VMs. On your workstation:

```bash
ssh -N -o ExitOnForwardFailure=yes -L 8001:127.0.0.1:8001 ubuntu@OPENSTACK_VM_IP
```

Visit `http://localhost:8001`. Both tunnels can coexist. Port 8001 is a host port; the container still listens on 8000. Image migration does not copy named volumes or trained models.

## API example

From the workstation with an active tunnel (or local container), using a prepared Adult training CSV:

```bash
curl -f http://localhost:8000/health
curl -f -F 'file=@train.csv' -F 'target=income' -F 'time_limit=60' http://localhost:8000/train
```

Use the returned job ID in `GET /jobs/JOB_ID` until status is `completed`, then request `/models/JOB_ID/metrics`. For predictions convert CSV to JSON:

```bash
python -c 'import pandas as pd; print(pd.read_csv("examples/prediction_samples.csv").to_json(orient="records"))' > rows.json
python -c 'import json; print(json.dumps({"rows":json.load(open("rows.json"))}))' > request.json
curl -f -H 'Content-Type: application/json' --data-binary @request.json http://localhost:8000/predict/JOB_ID
```

Replace `JOB_ID` with the completed job ID. Use the same input features as training (without target).

## Operations

`docker logs automl-studio`, `docker stats --no-stream`, `docker stop automl-studio` and `docker start automl-studio` support basic inspection and lifecycle control. Keep the named volume when replacing a container. Do not delete the volume unless intentionally removing all training artifacts. No authentication is implemented; SSH is the access boundary. Back up the volume separately if needed.
