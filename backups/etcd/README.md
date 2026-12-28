# Backup de etcd al NAS

k3s ya crea un snapshot de etcd a las 00:00 y otro a las 12:00, pero solo guarda
los 5 últimos y en el disco del master. Este CronJob los copia al NAS
(`192.168.1.65`) por SMB, a `backups/k3s-etcd`.

- Todos los días a las 00:30 y a las 12:30.
- Guarda 60 copias (30 días). Los snapshots manuales no se borran del NAS.
- Falla si no hay ningún snapshot de las últimas 24 horas.

Cubre los objetos de Kubernetes. Los datos de los volúmenes van aparte
(ver `backups/longhorn`).

## Requisitos

- El Secret `longhorn-smb-backup`, el mismo que usa Longhorn
  (ver `backups/longhorn/crear-secret.sh`).
- El token de k3s guardado en un gestor de contraseñas. Hace falta para restaurar
  y no se copia al NAS. Se ve en el master con:

```bash
sudo cat /var/lib/rancher/k3s/server/token
```

Los snapshots contienen los Secrets del clúster: `backups` no debe ser accesible
para otros usuarios del NAS.

## Instalación

```bash
kubectl apply -f 01-cronjob.yaml
```

## Lanzar una copia ahora

```bash
kubectl -n longhorn-system create job --from=cronjob/etcd-backup etcd-backup-manual-1
```

## Comprobar

```bash
kubectl -n longhorn-system get cronjob etcd-backup
kubectl -n longhorn-system logs job/etcd-backup-manual-1
```

## Restaurar

Hay que usar la misma versión de k3s que creó el snapshot. Copiarlo antes del NAS
al disco del master.

En una máquina nueva, instalar primero k3s sin arrancarlo, con el token guardado y
las mismas opciones que en el `README.md` principal:

```bash
curl -sfL https://get.k3s.io | INSTALL_K3S_SKIP_START=true \
  INSTALL_K3S_VERSION='<versión>' \
  K3S_TOKEN='<token guardado>' \
  INSTALL_K3S_EXEC="server <opciones>" sh -
```

Restaurar:

```bash
sudo systemctl stop k3s
sudo k3s server --cluster-reset \
  --cluster-reset-restore-path=/ruta/al/snapshot \
  --token='<token guardado>'
sudo systemctl start k3s
```

El clúster vuelve al estado del snapshot: lo creado después se pierde.
