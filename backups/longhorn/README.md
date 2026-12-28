# Backup semanal de Longhorn al NAS

Copia todos los volúmenes de Longhorn a la carpeta compartida `backups` del NAS
(`192.168.1.65`) por SMB, dentro de `backupstore`.

- Domingos a las 04:00, de uno en uno.
- Guarda 4 copias por volumen (un mes). Son incrementales.
- Incluye los volúmenes de servicios apagados y los que se creen en el futuro.

No cubre las fotos de Immich ni los vídeos, que ya viven en el NAS, ni etcd
(ver `backups/hosting/k3s-backup-to-nfs.sh`).

## Requisitos

Longhorn exige NFSv4 y el NAS solo sirve NFSv3 (probado el 2026-12-28), por eso va por SMB.

- SMB activado en el NAS (puerto 445), sin abrirlo en el router.
- Un usuario del NAS solo para esto, con lectura y escritura en `backups` y en nada más.

## Instalación

Guardar el usuario SMB en el clúster (pide la contraseña por teclado):

```bash
bash crear-secret.sh
```

Configurar el destino:

```bash
kubectl apply -f 01-backup-target.yaml
```

Esperar a que `AVAILABLE` sea `true`:

```bash
kubectl -n longhorn-system get backuptargets.longhorn.io
```

Tres volúmenes (Valheim, base de datos de Immich y AdGuard) apuntaban a un
destino antiguo, `nfs-server`, que ya no existe. Pasarlos a `default`:

```bash
for v in \
  pvc-1cc96378-6841-4e30-99d6-b02409d3f605 \
  pvc-71712c3c-4539-4c0d-b7c3-e2cddb1e583f \
  pvc-b7aa900c-4cc0-457b-b515-52ae90844e97
do
  kubectl -n longhorn-system patch volumes.longhorn.io "$v" \
    --type=merge -p '{"spec":{"backupTargetName":"default"}}'
done
```

Programar la tarea:

```bash
kubectl apply -f 02-recurring-job.yaml
```

## Lanzar una copia ahora

```bash
kubectl -n longhorn-system create job --from=cronjob/backup-semanal backup-manual-1
```

## Comprobar

`LASTBACKUPAT` tiene que ser reciente en todos los volúmenes:

```bash
kubectl -n longhorn-system get backupvolumes.longhorn.io
kubectl -n longhorn-system get backups.longhorn.io
```

## Ver las copias y restaurar

Abrir la web de Longhorn y entrar en <http://localhost:8080>:

```bash
kubectl -n longhorn-system port-forward svc/longhorn-frontend 8080:80
```

1. En **Backup and Restore**, elegir el volumen y la copia por fecha.
2. **Restore** con un nombre nuevo. El volumen original no se toca.
3. En **Volume**, esperar a que el restaurado esté en `Detached` y crear su PV/PVC
   en el namespace de la app, con un nombre de PVC nuevo.
4. Escalar la app a 0, cambiar el `claimName` de su manifiesto al PVC nuevo y
   volver a escalarla.
5. Comprobar los datos antes de borrar el volumen antiguo.

En los StatefulSet y en la base de datos de Immich (CloudNativePG) el nombre del PVC
es fijo, así que el paso 4 no vale tal cual. Immich además guarda un dump diario
en `backups/` dentro de su biblioteca.

Probado el 2026-12-28 con Jellyseerr. Conviene repetirlo cada pocos meses.
