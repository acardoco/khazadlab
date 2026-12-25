from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path
from django.http import HttpResponse
from league import views
from league.artwork import faction_image, player_photo, unit_icon

urlpatterns = [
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
    path("login/", LoginView.as_view()),
    path("logout/", LogoutView.as_view()),
    path("registro/", views.register),
    path("unirse/", views.join),
    path("partida/", views.report),
    path("resolver/<int:pk>/", views.resolve),
    path("health/", lambda request: HttpResponse("ok")),
]
