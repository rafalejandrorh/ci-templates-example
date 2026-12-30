# infra/ci-templates

Repositorio central de plantillas GitLab CI para el flujo GitFlow: Symfony, Kaniko, GitOps y Argo CD.

Copia **esta carpeta** a un proyecto GitLab propio. No la dejes dentro del repo de la aplicación.

## Contenido

```
ci/gitflow/
  pipeline.yml         punto de entrada (include:project)
  workflow.yml         develop, release/*, rama por defecto, tags
  php-symfony.yml      lint y PHPUnit
  sonarqube.yml        análisis en la rama por defecto
  kaniko.yml           build o reutilización por SHA; retag RC en release/*
  gitops-promote.yml   promote según la rama; SHA o RC
templates/symfony-argocd-gitflow.yml   el mismo pipeline como componente
```

## Publicar una versión

```sh
git tag -a v1.0.0 -m "pipeline GitFlow Symfony + Argo CD"
git push origin v1.0.0
```

Protege los tags `v*`. Los consumidores deben incluir `ref: "v1.0.0"` o un SHA, no `main`.

## Consumo con include:project

```yaml
include:
  - project: "infra/ci-templates"
    ref: "v1.0.0"
    file: "/ci/gitflow/pipeline.yml"
    inputs:
      gitops_app_path: "apps/app-gitflow"
      development_url: "https://development.gitflow.ejemplo.tld"
      qa_url: "https://qa.gitflow.ejemplo.tld"
      staging_url: "https://staging.gitflow.ejemplo.tld"
      production_url: "https://gitflow.ejemplo.tld"
```

## Consumo como componente

```yaml
include:
  - component: $CI_SERVER_FQDN/infra/ci-templates/symfony-argocd-gitflow@1.0.0
    inputs:
      gitops_app_path: "apps/app-gitflow"
      development_url: "https://development.gitflow.ejemplo.tld"
      qa_url: "https://qa.gitflow.ejemplo.tld"
      staging_url: "https://staging.gitflow.ejemplo.tld"
      production_url: "https://gitflow.ejemplo.tld"
```

El componente se puede usar en cuanto existe el tag. Publicarlo en el CI/CD Catalog es opcional.

## Inputs

| Input | Default | Uso |
| --- | --- | --- |
| `php_image` | `php:8.3-cli` | Imagen de lint y test |
| `gitops_app_path` | (obligatorio) | Carpeta del chart en `infra/gitops` |
| `development_url` | (obligatorio) | URL del environment development |
| `qa_url` | (obligatorio) | URL del environment QA |
| `staging_url` | (obligatorio) | URL del environment staging |
| `production_url` | (obligatorio) | URL del environment production |

## Variables que el pipeline espera

Definidas en el grupo o en el proyecto consumidor, nunca en este YAML:

- `SONAR_HOST_URL`, `SONAR_TOKEN`
- `GITOPS_SSH_KEY` (File, Protected)
- `GITOPS_REPO`
- `GITLAB_SSH_KNOWN_HOSTS`

El script de promoción descarga `yq` (mikefarah) desde GitHub. Si el runner no tiene salida a internet, publica una imagen interna con `git`, `openssh-client` y `yq`, y cambia `image:` en `.promote-gitops`.

## Permisos

Los proyectos consumidores, y las personas que lanzan pipelines, necesitan al menos **Reporter** sobre este proyecto si es privado.
