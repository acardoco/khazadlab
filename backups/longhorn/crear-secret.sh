#!/usr/bin/env bash
# Crea (o actualiza) el Secret con el usuario SMB que usa Longhorn en el NAS.
# La contraseña se pide por teclado: no se muestra ni queda en el historial.
set -euo pipefail

read -r -p "Usuario SMB del NAS: " SMB_USER
read -r -s -p "Contraseña: " SMB_PASS
echo

if [ -z "$SMB_USER" ] || [ -z "$SMB_PASS" ]; then
  echo "Usuario o contraseña vacíos, no se ha cambiado nada." >&2
  exit 1
fi

kubectl -n longhorn-system create secret generic longhorn-smb-backup \
  --from-file=CIFS_USERNAME=<(printf %s "$SMB_USER") \
  --from-file=CIFS_PASSWORD=<(printf %s "$SMB_PASS") \
  --dry-run=client -o yaml | kubectl apply -f -
