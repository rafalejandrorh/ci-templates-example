# Centralizar plantillas de GitLab CI

Un repositorio central evita copiar el mismo `.gitlab-ci.yml` en cada aplicación. El YAML compartido vive en un solo proyecto; las apps lo incluyen.

En estos ejemplos el proyecto central es `infra/ci-templates`. En la guía original, SonarQube se incluía desde `infra/sonarqube-gitlab`. Aquí SonarQube forma parte del mismo repo de plantillas, junto con lint, test, Kaniko y la promoción GitOps.

## Qué entra en el repo central

- Jobs ocultos reutilizables (`.php-ci`, `.promote-gitops`)
- El pipeline Symfony + Argo CD completo
- Inputs para lo que cambia por aplicación: path GitOps, URLs, versión de PHP
- Un componente equivalente en `templates/symfony-argocd.yml`
- El propio `.gitlab-ci.yml` del repo central, para validar las plantillas

## Qué se queda en cada aplicación

- Código, `Dockerfile`, `composer.lock`, `sonar-project.properties`
- Un `.gitlab-ci.yml` corto que solo hace `include`
- Variables y secretos del proyecto o del grupo
- La decisión de *cuándo* promover, si esa app tiene un flujo distinto

## Dos formas de incluir

### `include:project`

Es el mecanismo de la guía. No exige publicar en el CI/CD Catalog.

```yaml
include:
  - project: "infra/ci-templates"
    ref: "v1.0.0"
    file: "/ci/symfony-argocd.yml"
```

### Componente

Misma idea, con referencia versionada y, si lo publicas, ficha en el Catalog:

```yaml
include:
  - component: $CI_SERVER_FQDN/infra/ci-templates/symfony-argocd@1.0.0
    inputs:
      gitops_app_path: apps/app-symfony
```

Usa `include:project` si el equipo ya trabaja así. Pasa a componentes cuando varias personas deban descubrir, comparar y actualizar versiones.

## Versionado

| `ref` | Efecto |
| --- | --- |
| `v1.0.0` | Los consumidores eligen cuándo subir de versión |
| SHA completo | Queda fijada una revisión exacta |
| `main` | Cualquier merge en plantillas cambia todos los pipelines |

Publica tags protegidos. Prueba una versión nueva primero en una aplicación, luego en el resto.

Quien dispara el pipeline necesita al menos **Reporter** sobre el proyecto privado de plantillas. Si el include falla con `not found or access denied`, revisa ese permiso antes de tocar el YAML.

## Inputs frente a variables

Los **inputs** (`spec:inputs`) se interpolan al crear el pipeline: path del chart, URL, versión de PHP.

Las **variables** de CI siguen siendo el sitio de secretos y de valores de runtime: `SONAR_TOKEN`, `GITOPS_SSH_KEY`.

No pongas tokens en inputs ni en el YAML compartido.
