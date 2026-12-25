from django.contrib.auth.views import LogoutView
from django.urls import path
from django.http import HttpResponse
from league import starcraft, views
from league.artwork import faction_image, player_photo, unit_icon

urlpatterns = [
    path("starcraft/", starcraft.galaxy, name="galaxy"),
    path("starcraft/analisis/", starcraft.analysis, name="sc-analysis"),
    path("starcraft/records/", starcraft.records, name="sc-records"),
    path("starcraft/perfil/", starcraft.profile, name="sc-profile"),
    path("starcraft/icono/<int:pk>/", starcraft.icon, name="sc-icon"),
    path("starcraft/planeta/<str:name>/", starcraft.set_faction, name="sc-faction"),
    path("starcraft/planeta/<str:name>/nombre/", starcraft.rename_planet, name="sc-rename"),
    path("starcraft/unirse/", starcraft.join, name="sc-join"),
    path("starcraft/acuerdo/<int:pk>/", starcraft.agree, name="sc-agree"),
    path("starcraft/desafiar/", starcraft.challenge, name="sc-challenge"),
    path("starcraft/desafio/<int:pk>/", starcraft.answer, name="sc-answer"),
    path("starcraft/partida/", starcraft.report, name="sc-report"),
    path("starcraft/resolver/<int:pk>/", starcraft.resolve, name="sc-resolve"),
    path("unidades/<slug:slug>.png", unit_icon, name="unit-icon"),
    path("fotos/<int:pk>.jpg", player_photo, name="player-photo"),
    path("arte/<slug:slug>.jpg", faction_image, name="faction-image"),
    path("encuentro/<int:pk>/", views.duel, name="duel"),
    path("perfil/", views.profile),
    path("listas/", views.armies),
    path("listas/<int:pk>/", views.edit_army),
    path("calendario/", views.calendar),
    path("analisis/", views.analysis),
    path("", views.home),
    path("login/", views.SignIn.as_view()),
    path("logout/", LogoutView.as_view()),
    path("registro/", views.register),
    path("unirse/", views.join),
    path("partida/", views.report),
    path("resolver/<int:pk>/", views.resolve),
    path("health/", lambda request: HttpResponse("ok")),
]
