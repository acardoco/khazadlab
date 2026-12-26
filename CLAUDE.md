# Reglas del repo

## Estilo de los YAML

Aplica a todo YAML que se cree o edite aquí (manifiestos, values de Helm, etc.).

- Escribe siempre en formato desplegado: una clave por línea, con sus saltos e indentación.
- No uses mapas ni listas en una línea: nada de `{ app: web }` ni `[Ingress]`.
- Indenta con 2 espacios, también los elementos de una lista respecto a su clave.
- Única excepción: valores vacíos que no tienen otra forma, como `podSelector: {}` o `emptyDir: {}`.
- Al editar un archivo existente, cambia solo lo necesario; no reformatees el resto sin que se pida.

Referencia: `kubernetes/adhoc-services/almulmu/02_deployment.yaml`

```yaml
# Mal
ports:
- { protocol: TCP, port: 5432 }

# Bien
ports:
  - protocol: TCP
    port: 5432
```
