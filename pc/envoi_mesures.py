"""
RadarDrive — script du PC
Lit les mesures envoyées par l'Arduino sur le câble USB et les envoie au site.

Format envoyé par l'Arduino (fonction envoyerSite du code, une ligne toutes les 200 ms) :
    D:32;Z:1;V:58;A:RECULE;S:90;M:2
    D = distance en cm (D:- si rien n'est détecté)
    Z = zone (0, 1 ou 2)
    V = vitesse en % (0 à 100)
    A = action : RECULE, ARRET, PIVOT_G, PIVOT_D, DEMI_TOUR
        (RECULE = marche arrière : les feux de recul sont allumés)
    S = angle du servo (capteur à l'arrière) : 90 = dans l'axe, 160 = à gauche, 20 = à droite
    M = mode choisi avec le bouton : 1 = radar seul, 2 = arrêt devant l'obstacle, 3 = contournement

Les autres messages de l'Arduino (« [AUTO] Distance : ... », « OBSTACLE : arret »...) sont ignorés.

Utilisation :
    python envoi_mesures.py --port COM5                 (avec la voiture branchée)
    python envoi_mesures.py --simulation                (sans voiture : fausses mesures)
    python envoi_mesures.py --port COM5 --site https://radardrive.onrender.com --cle MA_CLE

Installation : pip install pyserial requests
"""

import argparse
import random
import time

import requests

# Correspondance entre les actions envoyées par l'Arduino et celles du site
ACTIONS = {
    "RECULE": "recule",
    "ARRET": "arret",
    "PIVOT_G": "pivot_gauche",
    "PIVOT_D": "pivot_droite",
    "DEMI_TOUR": "demi_tour",
    "AVANCE": "avance",
    "RALENTIT": "ralentit",
}

INTERVALLE_ENVOI = 1.0  # on envoie au maximum 1 mesure par seconde...


def lire_ligne(ligne):
    """Transforme 'D:32;Z:1;V:58;A:RECULE;S:90;M:2' en dictionnaire.
    Renvoie None pour toute autre ligne (messages de débogage de l'Arduino)."""
    ligne = ligne.strip()
    if not ligne.startswith("D:"):
        return None
    try:
        morceaux = {}
        for morceau in ligne.split(";"):
            cle, valeur = morceau.split(":")
            morceaux[cle.strip()] = valeur.strip()

        distance = None if morceaux["D"] in ("-", "") else float(morceaux["D"])
        return {
            "distance": distance,
            "zone": int(morceaux["Z"]),
            "vitesse": int(morceaux["V"]),
            "action": ACTIONS[morceaux["A"]],
            "angle_capteur": int(morceaux.get("S", 90)),
            "mode": int(morceaux.get("M", 1)),
        }
    except (ValueError, KeyError):
        return None


def envoyer(mesure, site, cle):
    """Envoie une mesure au site. Renvoie True si elle a été enregistrée."""
    try:
        reponse = requests.post(
            site.rstrip("/") + "/api/mesures/",
            json=mesure,
            headers={"X-API-KEY": cle},
            timeout=70,  # le site gratuit Render peut mettre ~1 min à se réveiller
        )
        if reponse.status_code == 201:
            return True
        print("  Refusée par le site :", reponse.status_code, reponse.text)
    except requests.RequestException as erreur:
        print("  Site injoignable :", erreur)
    return False


def faut_il_envoyer(mesure, derniere_envoyee, instant_dernier_envoi):
    """...sauf si la zone, l'action ou le mode changent : dans ce cas on envoie tout de suite."""
    if derniere_envoyee is None:
        return True
    for cle in ("zone", "action", "mode"):
        if mesure[cle] != derniere_envoyee[cle]:
            return True
    return time.time() - instant_dernier_envoi >= INTERVALLE_ENVOI


# ---------- Source 1 : la vraie voiture sur le câble USB ----------

def lignes_arduino(port, vitesse_serie):
    import serial  # importé ici pour que le mode simulation marche sans pyserial

    with serial.Serial(port, vitesse_serie, timeout=2) as liaison:
        print("Connectée à l'Arduino sur", port, "à", vitesse_serie, "bauds")
        while True:
            ligne = liaison.readline().decode("utf-8", errors="ignore")
            if ligne:
                yield ligne


# ---------- Source 2 : une voiture simulée (pour tester sans matériel) ----------

def ligne(distance, zone=None, vitesse=0, action="ARRET", angle=90, mode=1):
    """Construit une ligne au format de l'Arduino."""
    if zone is None:
        zone = 0 if distance is None or distance >= 50 else (1 if distance >= 20 else 2)
    d = "-" if distance is None else str(round(distance))
    return f"D:{d};Z:{zone};V:{vitesse};A:{action};S:{angle};M:{mode}"


def vitesse_selon_distance(d):
    """Même calcul que l'Arduino : PWM 110 à 200 entre 25 et 100 cm, converti en %."""
    if d is None or d >= 100:
        pwm = 200
    elif d < 25:
        pwm = 0
    else:
        pwm = 110 + (d - 25) * (200 - 110) / (100 - 25)
    return int(pwm * 100 / 255)


def recul_jusqu_obstacle(mode):
    """La voiture recule, l'obstacle se rapproche, elle freine vers 25 cm."""
    for _ in range(random.randint(2, 4)):
        yield ligne(None, vitesse=vitesse_selon_distance(None), action="RECULE", mode=mode)
        time.sleep(0.5)
    distance = random.randint(90, 130)
    while distance > 25:
        yield ligne(distance, vitesse=vitesse_selon_distance(distance), action="RECULE", mode=mode)
        distance -= random.randint(4, 8)
        time.sleep(0.5)
    yield ligne(distance, action="ARRET", mode=mode)
    time.sleep(1)


def lignes_simulees():
    """Enchaîne les 3 modes, comme si on appuyait sur le bouton de la voiture."""
    print("Mode simulation : fausses mesures, Ctrl+C pour arrêter")
    while True:
        # Mode 1 : radar seul, la voiture ne bouge pas, on approche la main
        for d in [120, 90, 70, 55, 45, 35, 28, 22, 17, 12, 15, 30, 60, None, None]:
            yield ligne(d, mode=1)
            time.sleep(0.5)

        # Mode 2 : recule et s'arrête devant l'obstacle (deux fois)
        for _ in range(2):
            yield from recul_jusqu_obstacle(mode=2)
            for _ in range(3):
                yield ligne(22, action="ARRET", mode=2)
                time.sleep(0.5)

        # Mode 3 : recule, s'arrête, regarde à gauche puis à droite, pivote ou fait demi-tour
        for _ in range(3):
            yield from recul_jusqu_obstacle(mode=3)
            gauche = random.choice([None, random.randint(15, 120)])
            droite = random.choice([None, random.randint(15, 120)])
            yield ligne(gauche, action="ARRET", angle=160, mode=3)
            time.sleep(1)
            yield ligne(droite, action="ARRET", angle=20, mode=3)
            time.sleep(1)
            g = 999 if gauche is None else gauche
            dr = 999 if droite is None else droite
            if g < 30 and dr < 30:
                action = "DEMI_TOUR"
            else:
                action = "PIVOT_G" if g >= dr else "PIVOT_D"
            yield ligne(None, vitesse=66, action=action, mode=3)
            time.sleep(1)


# ---------- Programme principal ----------

def main():
    parametres = argparse.ArgumentParser(description="Envoie les mesures de la voiture au site RadarDrive")
    parametres.add_argument("--port", help="port USB de l'Arduino, ex. COM5 (Windows) ou /dev/ttyUSB0")
    parametres.add_argument("--baud", type=int, default=115200,
                            help="vitesse de la liaison série, la même que Serial.begin() (115200 par défaut)")
    parametres.add_argument("--simulation", action="store_true", help="envoie de fausses mesures")
    parametres.add_argument("--site", default="http://127.0.0.1:8000", help="adresse du site")
    parametres.add_argument("--cle", default="cle-api-locale", help="clé API (variable API_KEY sur Render)")
    args = parametres.parse_args()

    if args.simulation:
        source = lignes_simulees()
    elif args.port:
        source = lignes_arduino(args.port, args.baud)
    else:
        parametres.error("indique --port COM5 ou --simulation")

    print("Envoi vers", args.site)
    derniere_envoyee = None
    instant_dernier_envoi = 0

    for texte in source:
        mesure = lire_ligne(texte)
        if mesure is None:
            continue  # message de débogage de l'Arduino : ignoré

        if faut_il_envoyer(mesure, derniere_envoyee, instant_dernier_envoi):
            if envoyer(mesure, args.site, args.cle):
                print("Envoyée :", mesure)
            derniere_envoyee = mesure
            instant_dernier_envoi = time.time()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nArrêt du script.")
