# grupo/otra-symfony

Segundo consumidor del mismo repositorio central. El pipeline no se copia: solo cambian el path GitOps y las URLs.

Copia `.gitlab-ci.yml` a la raíz de esa aplicación. El chart correspondiente está en `ejemplos/gitops/apps/otra-symfony`.

Cuando `infra/ci-templates` publique `v1.0.1`, esta app sigue en `v1.0.0` hasta que alguien suba el `ref` en un merge request.
