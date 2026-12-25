# Liga de los Reinos

Desde este directorio, con un registro accesible para ambos workers, sustituye el valor de IMAGE por tu ruta. Usa una etiqueta nueva por versión.

```bash
export IMAGE=registro.example.org/league-web:1
docker build -t "$IMAGE" .
docker push "$IMAGE"
kubectl create namespace league
kubectl -n league create secret generic league --from-literal=SECRET_KEY="$(openssl rand -hex 48)" --from-literal=POSTGRES_PASSWORD="$(openssl rand -hex 32)"
sed "s|league-web:1|$IMAGE|g" stack.yaml | kubectl apply -f -
kubectl -n league rollout status deployment/league --timeout=180s
```

Las dos réplicas serializan las migraciones mediante un bloqueo de PostgreSQL. PostgreSQL mantiene una instancia con PVC Longhorn. Conserva el Secret asociado al volumen.

Apunta liga.khazadlab.es a Traefik. La IP adicional de MetalLB sirve HTTP en la LAN. Usa siempre el dominio HTTPS para las cookies seguras. Para ejecutar las pruebas con una base de pruebas temporal, usa `kubectl -n league exec deployment/league -- python manage.py test`.

La portada selecciona la competición 1. Para añadir campañas, incorpora un modo con su propio cálculo en league/services.py y su vista. Los resultados se expresan desde la perspectiva del jugador que los registra.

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
