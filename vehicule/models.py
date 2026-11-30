from django.db import models


class Mesure(models.Model):
    """Une mesure envoyée par la voiture (Arduino -> câble USB -> script du PC -> site)."""

    ZONES = [
        (0, "Zone 0 - Rien à moins de 50 cm"),
        (1, "Zone 1 - Obstacle proche (20 à 50 cm)"),
        (2, "Zone 2 - Obstacle très proche (< 20 cm)"),
    ]

    MODES = [
        (1, "Mode 1 - Radar seul (voiture à l'arrêt)"),
        (2, "Mode 2 - Recule et s'arrête devant l'obstacle"),
        (3, "Mode 3 - Recule et contourne l'obstacle"),
    ]

    ACTIONS = [
        ("avance", "Avance"),
        ("ralentit", "Ralentit"),
        ("arret", "Arrêt"),
        ("pivot_gauche", "Pivote à gauche"),
        ("pivot_droite", "Pivote à droite"),
        ("demi_tour", "Demi-tour"),
        ("recule", "Recule"),
    ]

    # Date et heure de réception, remplie automatiquement par Django
    date = models.DateTimeField(auto_now_add=True)

    # Distance en cm. Vide quand le capteur ne détecte rien (route libre)
    distance = models.FloatField(null=True, blank=True)

    # 0, 1 ou 2 (voir ZONES)
    zone = models.PositiveSmallIntegerField(choices=ZONES)

    # Puissance des moteurs en % (0 à 100)
    vitesse = models.PositiveSmallIntegerField()

    # Ce que fait la voiture au moment de la mesure (voir ACTIONS)
    action = models.CharField(max_length=20, choices=ACTIONS, default="arret")

    # Direction du capteur (placé à l'arrière, sur le servo) : 90 = dans l'axe, 160 = à gauche, 20 = à droite
    angle_capteur = models.PositiveSmallIntegerField(default=90)

    # Mode choisi avec le bouton de la voiture (voir MODES)
    mode = models.PositiveSmallIntegerField(choices=MODES, default=1)

    # Feux de recul : True quand la voiture fait marche arrière (action "recule")
    feux_recul = models.BooleanField(default=False)

    class Meta:
        ordering = ["-date"]  # les plus récentes en premier

    def __str__(self):
        return f"{self.date:%d/%m %H:%M:%S} - {self.distance} cm - zone {self.zone}"
