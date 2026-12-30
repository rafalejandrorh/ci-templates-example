# infra/gitops

Fuente de verdad del despliegue. GitLab CI solo cambia `image.tag`. Argo CD lee este repositorio y aplica Helm.

```
apps/app-gitflow/     chart del ejemplo GitFlow
argocd/               Applications de desarrollo, QA, staging y producción
```

Desarrollo y QA despliegan el tag `$CI_COMMIT_SHA`. Staging y producción despliegan `RC1`, `RC2`, etc.

## Qué no va en Git

Crea a mano, en cada namespace:

- Secret `gitlab-registry` para pull de `registry.gitlab.ejemplo.tld`
- Secret `app-gitflow-secrets` con `APP_SECRET`, `DATABASE_URL`, etc.

## Aplicar las Applications una vez

```sh
kubectl apply -f argocd/app-gitflow-development.yaml
kubectl apply -f argocd/app-gitflow-qa.yaml
kubectl apply -f argocd/app-gitflow-staging.yaml
kubectl apply -f argocd/app-gitflow-production.yaml
```

Desarrollo, QA y staging sincronizan solos. Producción queda `OutOfSync` hasta el sync manual, además del job manual de GitLab.

## Rollback

Edita el `image.tag` del values del ambiente, haz commit y push. No uses `kubectl rollout undo` como camino principal: `selfHeal` devolvería el tag que sigue escrito aquí.
