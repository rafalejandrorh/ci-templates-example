# infra/ci-templates

Repositorio central de plantillas GitLab CI para aplicaciones Symfony que publican imagen y promocionan GitOps.

Copia **esta carpeta** a un proyecto GitLab propio. No la dejes dentro del repo de la aplicación.

## Contenido

```
ci/workflow.yml                         workflow, stages y tags del runner
ci/php-symfony.yml                      lint PHP-CS-Fixer y PHPUnit + Clover
ci/sonarqube.yml                        análisis en la rama por defecto
ci/kaniko.yml                           build y push de la imagen
ci/gitops-promote.yml                   promoción staging / producción
ci/symfony-argocd.yml                   pipeline completo (include:project)
ci/gitops-promote-cuatro-ambientes.yml  promoción desarrollo → QA → staging → producción
ci/symfony-argocd-cuatro-ambientes.yml  pipeline de cuatro ambientes
templates/symfony-argocd.yml            el mismo pipeline como componente
templates/symfony-argocd-cuatro-ambientes.yml
```

## Publicar una versión

```sh
git tag -a v1.0.0 -m "pipeline Symfony + Argo CD"
git push origin v1.0.0
```

Protege los tags `v*`. Los consumidores deben incluir `ref: "v1.0.0"` o un SHA, no `main`.

## Consumo con include:project

```yaml
include:
  - project: "infra/ci-templates"
    ref: "v1.0.0"
    file: "/ci/symfony-argocd.yml"
    inputs:
      gitops_app_path: "apps/app-symfony"
      staging_url: "https://staging.app.ejemplo.tld"
      production_url: "https://app.ejemplo.tld"
```

## Consumo como componente

```yaml
include:
  - component: $CI_SERVER_FQDN/infra/ci-templates/symfony-argocd@1.0.0
    inputs:
      gitops_app_path: "apps/app-symfony"
      staging_url: "https://staging.app.ejemplo.tld"
      production_url: "https://app.ejemplo.tld"
```

El componente se puede usar en cuanto existe el tag. Publicarlo en el CI/CD Catalog es opcional.

## Inputs

| Input | Default | Uso |
| --- | --- | --- |
| `php_image` | `php:8.3-cli` | Imagen de lint y test |
| `gitops_app_path` | (obligatorio) | Carpeta del chart en `infra/gitops` |
| `staging_url` | (obligatorio en el pipeline de 2 ambientes) | URL del environment staging |
| `production_url` | (obligatorio) | URL del environment production |
| `development_url` / `qa_url` | solo en la variante de 4 ambientes | URLs de esos environments |

## Variables que el pipeline espera

Definidas en el grupo o en el proyecto consumidor, nunca en este YAML:

- `SONAR_HOST_URL`, `SONAR_TOKEN`
- `GITOPS_SSH_KEY` (File, Protected)
- `GITOPS_REPO`
- `GITLAB_SSH_KNOWN_HOSTS`

El script de promoción descarga `yq` (mikefarah) desde GitHub. Si el runner no tiene salida a internet, publica una imagen interna con `git`, `openssh-client` y `yq`, y cambia `image:` en `.promote-gitops`.

## Permisos

Los proyectos consumidores, y las personas que lanzan pipelines, necesitan al menos **Reporter** sobre este proyecto si es privado.
