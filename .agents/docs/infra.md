# Infra

The service runs on OpenShift in the City's Platta platform. Azure DevOps pipelines build and deploy it.
The `infra` module of `just` has recipes for OpenShift and Azure. See `just infra help`.

## Pipelines repository

The deploy configuration is in a separate repository:
`git@ssh.dev.azure.com:v3/City-of-Helsinki/tilavarauspalvelu/tilavarauspalvelu-pipelines`.

- `devops/core/` has the OpenShift objects of the backend: routes, deployment config, PVC and config map.
- `components/tilavarauspalvelu-varnish/` has the Helm values for Varnish. The Helm chart is in the Platta templates repository.
- Azure DevOps variable groups set many values, for example `MEDIA_ROOT`, `MEDIA_URL` and `VARNISH_*`. They are not in the repository.

## Platta templates

A template named as `<file>@templates` comes from the `pipeline-templates` repository in the `devops-toolchain` project.
The pipelines use its `dev` branch. Read a template before you assume what it accepts, for example `dependsOn`.
After `just infra az-login`, read a file with:

```bash
az devops invoke --org https://dev.azure.com/City-of-Helsinki --area git --resource items \
  --route-parameters project=devops-toolchain repositoryId=pipeline-templates \
  --query-parameters path=/<path> versionDescriptor.version=dev versionDescriptor.versionType=branch includeContent=true \
  --api-version 7.1 -o json | jq -r .content
```

Platta owns the templates and the shared pipelines. Give feedback on them to Platta. Do not propose changes to them.

## A deploy fails

A deploy can fail when Platta upgrades the cluster or the shared agent pool "Default". Then the cause is not in our code.
A new run after the upgrade usually works. Check these signs before you debug the code or recent pull requests:

- The Azure job error says "We stopped hearing from agent pipeline-agent-...".
- The job result is "abandoned". The log starts with "This job was abandoned".
- The step log stops in the middle with no timeout error, often in "Wait until rollout has completed".
- OpenShift shows that the rollout finished before Azure gave up. Compare the deployer pod times with the job.
- Many agents in the pool "Default" have a new agent version from the same day. The old agents are offline.
- Platta writes about the upgrade in its Slack notification channel. Ask the user to check it.

Use `just infra az-build <id>`, `just infra az-build-log <id>` and `just infra oc-status <env>`.
List the agents with `az pipelines agent list --org https://dev.azure.com/City-of-Helsinki --pool-id 1 --include-last-completed-request`.

## Database dumps

The database dump pipeline uses a default target name. A new run overwrites the last dump, unless the run gets a name by hand.
When the user plans more than one dump, remind them to name each run.
