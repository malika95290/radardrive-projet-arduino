from django.contrib import admin

from .models import Mesure


@admin.register(Mesure)
class MesureAdmin(admin.ModelAdmin):
    list_display = ["date", "mode", "distance", "zone", "vitesse", "action", "angle_capteur", "feux_recul"]
    list_filter = ["mode", "zone", "action", "feux_recul"]
