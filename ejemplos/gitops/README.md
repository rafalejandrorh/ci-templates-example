# infra/gitops

Fuente de verdad del despliegue. GitLab CI solo cambia `image.tag`. Argo CD lee este repositorio y aplica Helm.

```
apps/app-symfony/              chart de la guía (staging + producción)
apps/otra-symfony/             segundo chart; mismos templates, otros values
apps/app-cuatro-ambientes/     chart con values de desarrollo, QA, staging y producción
argocd/                        Applications
```

## Qué no va en Git

Crea a mano, en cada namespace:

- Secret `gitlab-registry` para pull de `registry.gitlab.ejemplo.tld`
- Secret `app-symfony-secrets` / `otra-symfony-secrets` con `APP_SECRET`, `DATABASE_URL`, etc.

## Aplicar las Applications una vez

```sh
kubectl apply -f argocd/app-symfony-staging.yaml
kubectl apply -f argocd/app-symfony-production.yaml
```

Staging sincroniza solo. Producción queda `OutOfSync` hasta el sync manual, además del job manual de GitLab.

## Rollback

Edita el `image.tag` del values del ambiente, haz commit y push. No uses `kubectl rollout undo` como camino principal: `selfHeal` devolvería el tag que sigue escrito aquí.
