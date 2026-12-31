# Liga de los Reinos

El workflow `build-league-web` publica la imagen en GHCR al subir cambios de la aplicación o del propio workflow. También puedes ejecutarlo desde GitHub Actions. El manifiesto usa `ghcr.io/acardoco/khazadlab/league-web:main` para la web y las migraciones.

Para el primer despliegue, espera a que termine el workflow en `main`. Desde este directorio, crea el namespace y los secretos. Para descargar la imagen privada, usa tu usuario de GitHub y un token con permiso `read:packages` y acceso al paquete.

```bash
kubectl create namespace league
read -rp 'Usuario de GitHub: ' GHCR_USER
read -rsp 'Token de GHCR: ' GHCR_TOKEN
echo
kubectl -n league create secret docker-registry ghcr-creds --docker-server=ghcr.io --docker-username="$GHCR_USER" --docker-password="$GHCR_TOKEN"
unset GHCR_TOKEN
kubectl -n league create secret generic league --from-literal=SECRET_KEY="$(openssl rand -hex 48)" --from-literal=POSTGRES_PASSWORD="$(openssl rand -hex 32)"
kubectl apply -f stack.yaml
kubectl -n league rollout status deployment/league --timeout=180s
```

Para actualizar a una nueva imagen de `main` tras su publicación, reinicia el Deployment sin volver a crear los secretos.

```bash
kubectl -n league rollout restart deployment/league
kubectl -n league rollout status deployment/league --timeout=180s
```

Las dos réplicas serializan las migraciones mediante un bloqueo de PostgreSQL. PostgreSQL mantiene una instancia con PVC Longhorn. Conserva el Secret asociado al volumen.

Apunta liga.khazadlab.es a Traefik. La IP adicional de MetalLB sirve HTTP en la LAN. Usa siempre el dominio HTTPS para las cookies seguras. Para ejecutar las pruebas con una base de pruebas temporal, usa `kubectl -n league exec deployment/league -- python manage.py test`.

La portada selecciona la competición 1 de Age of Sigmar. Los resultados se expresan desde la perspectiva del jugador que los registra.

## StarCraft · Sector Sneaky

En `/starcraft/` cada jugador se apunta con su cuenta habitual y recibe un color estable. Las migraciones `0011` a `0016` preparan la campaña sin ejecutar `launch`. Si ya hay partidas confirmadas, el último ganador de cada planeta empieza como dueño.

Para cambiar un nombre, selecciona el planeta y abre **Editar nombre** en su ficha. El nombre visible admite hasta 30 caracteres y debe ser único. La URL y las partidas conservan el identificador original.

En la demo, Andre tiene el permiso `league.change_planet`. Para concederlo en el homelab, sustituye `USUARIO` por el nombre de acceso de la persona que administrará los nombres y ejecuta una vez

```bash
kubectl -n league exec deployment/league -- python manage.py shell -c 'from django.contrib.auth.models import User, Permission; User.objects.get(username="USUARIO").user_permissions.add(Permission.objects.get(content_type__app_label="league", codename="change_planet"))'
```

La cuenta de acceso es común y la inscripción es independiente para cada juego. En **StarCraft → Editar perfil** puedes cambiar el nombre de campaña, la plantilla y el icono sin modificar Age of Sigmar. El nombre inicial se copia una vez del usuario de acceso. Los perfiles existentes empiezan con la plantilla Terran. Puedes subir un JPG, PNG o WebP de hasta 5 MB o recuperar el icono de tu plantilla.

La ficha de cada planeta permite al dueño elegir entre el efecto del perfil, el radar Terran, las esporas Zerg y los cristales Protoss. Al cambiar de dueño se aplica la plantilla del nuevo jugador. El efecto es visual y puedes elegir las facciones de cada batalla por separado.

En **StarCraft → Análisis** puedes ordenar la clasificación por planetas actuales o por victorias. Solo cuentan las partidas confirmadas de campaña, salvo que actives **Incluir partidas libres**. El porcentaje de victorias se calcula sobre todas las partidas del filtro, incluidos los empates. Los traspasos por abandono solo afectan al control del sector.

- Cada pareja empieza con 1.000 minerales por jugador. En **Acuerdos** uno propone subir a 2.000 y el otro acepta. El acuerdo desbloquea los 2.000 para esa pareja, pero no obliga a usarlos. Al registrar cada partida se elige entre 1.000 y 2.000.
- Los nueve planetas se pueden conquistar. Selecciona un planeta y lanza un desafío al dueño o, si es neutral, a quien quieras. Cada planeta admite un desafío activo. El retador puede retirarlo antes de que se acepte.
- El dueño dispone de un mes natural para aceptar, hasta la misma hora de Madrid del mes siguiente o el último día si ese mes es más corto. Al vencer el plazo, el retador recibe el planeta por abandono. Si el planeta era neutral sigue libre. La web aplica los vencimientos al consultar el mapa, lanzar un desafío o responder, sin tareas programadas.
- Tras aceptar ya no corre el plazo. Cualquiera de los dos registra la partida y el otro confirma o rechaza el resultado. Una victoria confirmada da el planeta al ganador. Un empate o una partida libre dejan el mapa igual.
- En **StarCraft → Récords** se guardan los dominios de cada planeta, los emperadores del sector y su duración, el máximo de planetas a la vez y la victoria más holgada. Es emperador quien controla al menos la mitad de los planetas (cinco de nueve) mientras los conserve. Los puntos de victoria son opcionales y solo sirven para ese último récord, que no cuenta partidas libres.
- La migración `0016` reconstruye los dominios anteriores con las batallas confirmadas y los abandonos. De esas batallas solo consta el día en que se registraron, así que las fechas antiguas son aproximadas.
- Para probar ambos lados del desafío de Nix, alterna entre `/starcraft/?demo=Andre` y `/starcraft/?demo=Elena` en la demo.

Para empezar otra campaña con el mapa vacío, ejecuta

```bash
kubectl -n league exec deployment/league -- python manage.py new_campaign
```

El comando deja todos los planetas neutrales, cancela los desafíos activos y elimina las partidas sin confirmar. No se puede deshacer. Conserva los récords, las batallas confirmadas, los jugadores, los nombres de los planetas y los acuerdos de minerales. No borres filas a mano para reiniciar, porque los récords salen de ellas.

## Temporada 2027

Con al menos dos inscritos y antes de registrar partidas, ejecuta una vez

```bash
kubectl -n league exec deployment/league -- python manage.py launch
```

El comando publica las dos vueltas iniciales. Cada alta posterior añade dos partidas por rival al final del calendario, desde la inscripción o el inicio de la temporada hasta el cierre común, inclusive. Los cruces anteriores conservan sus jornadas, mapas, listas y resultados. Puedes jugar en cualquier orden. Para cambiar el intervalo o los mapas antes del sorteo edita league/schedule.py. Fuente: [General’s Handbook 2026–27](https://www.wahapedia.ru/aos4/the-rules/general-s-handbook-2026-27/).

La demo local se inicia con python demo.py y genera ocho jugadores en memoria. Usuario Andre, contraseña Reinos2026!

## Ilustraciones de las facciones

Games Workshop · Age of Sigmar y Warhammer Community. Imágenes locales utilizadas en los perfiles y encuentros.

- [Blades of Khorne](https://ageofsigmar.com/wp-content/uploads/2024/07/EchhvHhcHXVVnz4w-1024x576.jpg)
- [Cities of Sigmar](https://ageofsigmar.com/wp-content/uploads/2024/07/f2en9L3iSHAHlh51-1024x576.jpg)
- [Daughters of Khaine](https://ageofsigmar.com/wp-content/uploads/2024/07/GK0yoARcz6EH8mmI-1024x576.jpg)
- [Disciples of Tzeentch](https://ageofsigmar.com/wp-content/uploads/2024/07/nQ88t3CUPI2EniHa-1024x576.jpg)
- [Flesh-eater Courts](https://ageofsigmar.com/wp-content/uploads/2024/07/Zgj2YzJJ218ldvvV-1024x576.jpg)
- [Gloomspite Gitz](https://ageofsigmar.com/wp-content/uploads/2024/07/wMgSXmHmTmHfh4NK-1024x576.jpg)
- [Hedonites of Slaanesh](https://ageofsigmar.com/wp-content/uploads/2024/07/0Uh3J0O5mhxqt2qv-1024x576.jpg)
- [Helsmiths of Hashut](https://assets.warhammer-community.com/aos_helsmithslore-sep03-2-share-fgjezvvj01.jpg)
- [Idoneth Deepkin](https://ageofsigmar.com/wp-content/uploads/2024/07/O2rnwwTzyT7lGcOD-1024x576.jpg)
- [Ironjawz](https://assets.warhammer-community.com/articles/d46edea1-46c8-4e8d-86de-d61c9eb94056/qurrfw55su6mmitf.jpg)
- [Kharadron Overlords](https://ageofsigmar.com/wp-content/uploads/2024/07/fyymBobudvupHLFd-1024x576.jpg)
- [Khazalite Holds](https://assets.warhammer-community.com/articles/0-2026/october/wc-05-10/aos_khazlore-oct08-2-share-aih4ypplpr.jpg)
- [Kruleboyz](https://ageofsigmar.com/wp-content/uploads/2024/07/LHYYAv5aSiLEVsDY-1024x576.jpg)
- [Lumineth Realm-lords](https://ageofsigmar.com/wp-content/uploads/2024/07/XVLEXoLEyhcEVer7-1024x576.jpg)
- [Maggotkin of Nurgle](https://ageofsigmar.com/wp-content/uploads/2024/07/JpKOIfec8XCP1pQl-1024x576.jpg)
- [Nighthaunt](https://ageofsigmar.com/wp-content/uploads/2024/07/H4nIhnJrso8OKSde-1024x576.jpg)
- [Ogor Mawtribes](https://ageofsigmar.com/wp-content/uploads/2024/07/2b4Uz5EKegjbczxh-1024x576.jpg)
- [Ossiarch Bonereapers](https://ageofsigmar.com/wp-content/uploads/2024/07/Hy8sA4fG60DrJy9C-1024x576.jpg)
- [Seraphon](https://ageofsigmar.com/wp-content/uploads/2024/07/i6AVe8fPcJaHNUQI-1024x576.jpg)
- [Skaven](https://ageofsigmar.com/wp-content/uploads/2024/07/nEsUQjI3KfI5dWpn-1024x576.jpg)
- [Slaves to Darkness](https://ageofsigmar.com/wp-content/uploads/2024/07/EjIf6I1zC8vGwyAW-1024x576.jpg)
- [Sons of Behemat](https://ageofsigmar.com/wp-content/uploads/2024/07/PSga92WITVv5HKko-1024x576.jpg)
- [Soulblight Gravelords](https://ageofsigmar.com/wp-content/uploads/2024/07/dZg3zk6cd8mfPLX8-1024x576.jpg)
- [Stormcast Eternals](https://ageofsigmar.com/wp-content/uploads/2024/07/ryNEteQXjUdgvK1g-1024x576.jpg)
- [Sylvaneth](https://ageofsigmar.com/wp-content/uploads/2024/07/ALfQnMIJ5nms3ZDM-1024x576.jpg)
- [Aqshy](https://ageofsigmar.com/wp-content/uploads/2024/07/zmpFYDBtNGqczEit-1024x577.jpg)

## Iconos de unidades

Lorc y Delapouite, [Game-icons.net](https://game-icons.net/), [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).

- [Blood Knights · Delapouite](https://game-icons.net/1x1/delapouite/black-knight-helm.html)
- [Boingrot Bounderz · Delapouite](https://game-icons.net/1x1/delapouite/goblin-head.html)
- [Bull Centaurs · Delapouite](https://game-icons.net/1x1/delapouite/centaur.html)
- [Clanrats · Delapouite](https://game-icons.net/1x1/delapouite/rat.html)
- [Deathrattle Skeletons · Lorc](https://game-icons.net/1x1/lorc/sharped-teeth-skull.html)
- [Dire Wolves · Lorc](https://game-icons.net/1x1/lorc/wolf-head.html)
- [Dominator Engine · Delapouite](https://game-icons.net/1x1/delapouite/metal-golem-head.html)
- [Dryads · Lorc](https://game-icons.net/1x1/lorc/evil-tree.html)
- [Flameseekers · Delapouite](https://game-icons.net/1x1/delapouite/lightning-flame.html)
- [Hearthguard · Delapouite](https://game-icons.net/1x1/delapouite/dwarf-face.html)
- [Infernal Cohort · Lorc](https://game-icons.net/1x1/lorc/horned-helm.html)
- [Kroxigor · Lorc](https://game-icons.net/1x1/lorc/croc-jaws.html)
- [Kurnoth Hunters · Delapouite](https://game-icons.net/1x1/delapouite/archer.html)
- [Liberators · Delapouite](https://game-icons.net/1x1/delapouite/warhammer.html)
- [Magmadroth · Lorc](https://game-icons.net/1x1/lorc/dragon-breath.html)
- [Rat Ogors · Delapouite](https://game-icons.net/1x1/delapouite/ogre.html)
- [Rockgut Troggoths · Delapouite](https://game-icons.net/1x1/delapouite/rock-golem.html)
- [Saurus Warriors · Lorc](https://game-icons.net/1x1/lorc/lizardman.html)
- [Skinks · Lorc](https://game-icons.net/1x1/lorc/gecko.html)
- [Squig Herd · Lorc](https://game-icons.net/1x1/lorc/carnivore-mouth.html)
- [Stardrake · Lorc](https://game-icons.net/1x1/lorc/dragon-head.html)
- [Stormfiends · Lorc](https://game-icons.net/1x1/lorc/robot-golem.html)
- [Treelord · Lorc](https://game-icons.net/1x1/lorc/ent-mouth.html)
- [Vindictors · Lorc](https://game-icons.net/1x1/lorc/spears.html)
