from django.urls import path

from .views import (
    detalle_experiencia,
    hazte_miembro,
    pagina_experiencias,
    pagina_hospedaje,
    pagina_inicio,
)

urlpatterns = [
    path('', pagina_inicio, name='inicio'),
    path('experiencias/', pagina_experiencias, name='experiencias'),
    path('experiencias/<int:pk>/', detalle_experiencia, name='experiencia_detalle'),
    path('hospedaje/', pagina_hospedaje, name='hospedaje'),
    path('restaurantes/', pagina_inicio, name='restaurantes'),
    path('hazte_miembro/', hazte_miembro, name='hazte_miembro'),
]
