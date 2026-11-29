# Task Manager – End-to-End DevOps Capstone (ENSP461)

Flask + PostgreSQL task manager (login, CRUD, REST API, `/health`, `/metrics`).

## Run locally
```bash
pip install -r app/requirements.txt && pytest tests     # tests
docker compose up --build                               # http://localhost:5000
```

## Kubernetes (kind or minikube)
```bash
# edit YOUR_DOCKERHUB_USER in k8s/app.yaml and Jenkinsfile first
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/
kubectl -n taskapp get pods
minikube service task-app -n taskapp --url     # or kind: kubectl port-forward svc/task-app 8080:80 -n taskapp

# Demos for the viva
kubectl -n taskapp scale deployment task-app --replicas=4              # scaling
kubectl -n taskapp set image deployment/task-app web=USER/task-manager:2   # rolling update
kubectl -n taskapp rollout undo deployment/task-app                    # rollback
```

## REST API (login first; session cookie)
`GET/POST /api/tasks`, `GET/PUT/DELETE /api/tasks/<id>`

## Jenkins
Create a Pipeline job from SCM, add credential `dockerhub-creds`, enable GitHub webhook
(`http://<jenkins>/github-webhook/`). Jenkins needs docker, kubectl, python3-venv.

## Phase map
| Phase | Where |
|---|---|
| 1 Git | this repo (use feature branches + PRs) |
| 2 Jenkins | `Jenkinsfile` |
| 3 Docker | `Dockerfile`, `docker-compose.yml` |
| 4 Kubernetes | `k8s/` |
| 5 Ansible | `ansible/` (todo) |
| 6 Terraform | `terraform/` (todo) |
| 7-8 Monitoring/Logging | Helm: kube-prometheus-stack, EFK (todo) |
| 9 Security | SonarQube stage, RBAC, secrets (todo) |
| 10-11 Strategy/GitOps | Argo CD + canary/blue-green (todo) |
