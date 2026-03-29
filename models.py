from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone
from datetime import timedelta


class User(AbstractUser):
    ROLE_CHOICES = [
        ('etudiant', 'Étudiant'),
        ('professeur', 'Professeur'),
    ]
    NIVEAU_CHOICES = [
        ('4eme', '4ème'),
        ('3eme', '3ème'),
        ('2nde_s', '2nde S'),
        ('1ere_s', '1ère S'),
        ('ts', 'Terminale S'),
    ]
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='etudiant')
    niveau = models.CharField(max_length=20, choices=NIVEAU_CHOICES, blank=True, null=True)
    telephone = models.CharField(max_length=20, blank=True, null=True)
    photo = models.ImageField(upload_to='profils/', blank=True, null=True)
    est_bloque = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.get_full_name()} ({self.role})"


class Matiere(models.Model):
    nom = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    prix = models.DecimalField(max_digits=10, decimal_places=2, default=6000)

    def __str__(self):
        return self.nom


class Cours(models.Model):
    NIVEAU_CHOICES = [
        ('4eme', '4ème'),
        ('3eme', '3ème'),
        ('2nde_s', '2nde S'),
        ('1ere_s', '1ère S'),
        ('ts', 'Terminale S'),
    ]
    titre = models.CharField(max_length=200)
    description = models.TextField()
    matiere = models.ForeignKey(Matiere, on_delete=models.CASCADE, related_name='cours')
    niveau = models.CharField(max_length=20, choices=NIVEAU_CHOICES)
    professeur = models.ForeignKey(User, on_delete=models.CASCADE, related_name='cours_crees')
    date_creation = models.DateTimeField(auto_now_add=True)
    ordre = models.IntegerField(default=0)

    class Meta:
        ordering = ['ordre']

    def __str__(self):
        return f"{self.titre} - {self.niveau}"


class Lecon(models.Model):
    cours = models.ForeignKey(Cours, on_delete=models.CASCADE, related_name='lecons')
    titre = models.CharField(max_length=200)
    contenu = models.TextField()
    video_url = models.URLField(blank=True, null=True)
    fichier_pdf = models.FileField(upload_to='lecons/pdfs/', blank=True, null=True)
    lien_direct = models.URLField(blank=True, null=True, help_text="Lien Google Meet ou Zoom")
    date_cours_direct = models.DateTimeField(blank=True, null=True)
    ordre = models.IntegerField(default=0)
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['ordre']

    def __str__(self):
        return self.titre


class Exercice(models.Model):
    TYPE_CHOICES = [
        ('qcm', 'QCM — Choix multiple'),
        ('vrai_faux', 'Vrai ou Faux'),
        ('texte', 'Réponse texte libre'),
        ('calcul', 'Exercice de calcul'),
        ('pdf', 'Fichier PDF'),
    ]

    lecon = models.ForeignKey(Lecon, on_delete=models.CASCADE, related_name='exercices')
    type_exercice = models.CharField(max_length=20, choices=TYPE_CHOICES, default='qcm')
    question = models.TextField()
    
    # Champs QCM
    choix_a = models.CharField(max_length=200, blank=True, null=True)
    choix_b = models.CharField(max_length=200, blank=True, null=True)
    choix_c = models.CharField(max_length=200, blank=True, null=True)
    choix_d = models.CharField(max_length=200, blank=True, null=True)
    bonne_reponse = models.CharField(max_length=200, blank=True, null=True)
    
    # Champs texte/calcul
    reponse_attendue = models.TextField(blank=True, null=True, 
    help_text="Réponse attendue pour correction manuelle")
    
    # Fichier PDF
    fichier_pdf = models.FileField(upload_to='exercices/pdfs/', blank=True, null=True)
    
    explication = models.TextField(blank=True, null=True)
    points = models.IntegerField(default=1, help_text="Points sur 20")
    ordre = models.IntegerField(default=0)
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['ordre']

    def __str__(self):
        return f"{self.get_type_exercice_display()} — {self.question[:50]}"


class Abonnement(models.Model):
    etudiant = models.ForeignKey(User, on_delete=models.CASCADE, related_name='abonnements')
    matiere = models.ForeignKey(Matiere, on_delete=models.CASCADE)
    confirme_par_prof = models.BooleanField(default=False)  # ← NOUVEAU
    telephone_paiement = models.CharField(max_length=20, blank=True, null=True)  # ← NOUVEAU
    reference_paiement = models.CharField(max_length=100, blank=True, null=True)  # ← NOUVEAU
    moyen_paiement = models.CharField(max_length=20, blank=True, null=True)  # ← NOUVEAU

    niveau = models.CharField(max_length=20, choices=[
        ('4eme', '4ème'),
        ('3eme', '3ème'),
        ('2nde_s', '2nde S'),
        ('1ere_s', '1ère S'),
        ('ts', 'Terminale S'),
    ], blank=True, null=True)
    date_debut = models.DateTimeField(auto_now_add=True)
    date_fin = models.DateTimeField()
    paye = models.BooleanField(default=False)
    montant = models.DecimalField(max_digits=10, decimal_places=2, default=6000)

    def save(self, *args, **kwargs):
        if not self.pk:
            # Valide jusqu'au 31 juillet de l'année scolaire
            from django.utils import timezone
            now = timezone.now()
            # Si on est apres juillet, l'annee scolaire se termine juillet prochain
            if now.month >= 9:
                annee_fin = now.year + 1
            else:
                annee_fin = now.year
            self.date_fin = now.replace(
                year=annee_fin, month=7, day=31,
                hour=23, minute=59, second=59
            )
        super().save(*args, **kwargs)

    def est_actif(self):
        from django.utils import timezone
        return self.paye and timezone.now() <= self.date_fin

    def __str__(self):
        return f"{self.etudiant} - {self.matiere} - {self.niveau}"
    



class Progression(models.Model):
    etudiant = models.ForeignKey(User, on_delete=models.CASCADE, related_name='progressions')
    lecon = models.ForeignKey(Lecon, on_delete=models.CASCADE)
    terminee = models.BooleanField(default=False)
    date_completion = models.DateTimeField(blank=True, null=True)

    class Meta:
        unique_together = ('etudiant', 'lecon')

    def __str__(self):
        return f"{self.etudiant} - {self.lecon}"


class ReponseExercice(models.Model):
    etudiant = models.ForeignKey(User, on_delete=models.CASCADE)
    exercice = models.ForeignKey(Exercice, on_delete=models.CASCADE, related_name='reponses')
    reponse_donnee = models.TextField(blank=True, null=True)
    est_correcte = models.BooleanField(null=True)  # None = pas encore corrigé
    note = models.DecimalField(max_digits=4, decimal_places=2, default=0)
    corrige_par_prof = models.BooleanField(default=False)
    commentaire_prof = models.TextField(blank=True, null=True)
    date_reponse = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.etudiant} — {self.exercice}"


class MessageForum(models.Model):
    auteur = models.ForeignKey(User, on_delete=models.CASCADE, related_name='messages')
    cours = models.ForeignKey(Cours, on_delete=models.CASCADE, related_name='messages')
    contenu = models.TextField()
    date_envoi = models.DateTimeField(auto_now_add=True)
    parent = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='reponses')

    class Meta:
        ordering = ['date_envoi']

    def __str__(self):
        return f"{self.auteur} - {self.date_envoi}"
    
class Notification(models.Model):
    destinataire = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    expediteur = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications_envoyees', null=True)
    sujet = models.CharField(max_length=200)
    message = models.CharField(max_length=255)
    lien = models.CharField(max_length=500, blank=True, null=True)
    lue = models.BooleanField(default=False)
    date_envoi = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date_envoi']

    def __str__(self):
        return f"Notification pour {self.utilisateur} - {self.message[:20]}"
    
class ExamenBlanc(models.Model):
    titre = models.CharField(max_length=200)
    matiere = models.ForeignKey(Matiere, on_delete=models.CASCADE)
    niveau = models.CharField(max_length=20, choices=User.NIVEAU_CHOICES)
    duree_minutes = models.IntegerField(default=60)
    date_debut = models.DateTimeField(null=True, blank=True)
    date_fin = models.DateTimeField(null=True, blank=True)
    actif = models.BooleanField(default=False)
    date_creation = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.titre

    def est_disponible(self):
        now = timezone.now()
        if self.date_debut and self.date_fin:
            return self.actif and self.date_debut <= now <= self.date_fin
        return self.actif


class QuestionExamen(models.Model):
    TYPE_CHOICES = [
        ('qcm', 'QCM'),
        ('vrai_faux', 'Vrai/Faux'),
        ('calcul', 'Calcul'),
    ]
    examen = models.ForeignKey(ExamenBlanc, on_delete=models.CASCADE, related_name='questions')
    question = models.TextField()
    type_question = models.CharField(max_length=20, choices=TYPE_CHOICES, default='qcm')
    choix_a = models.CharField(max_length=200, blank=True)
    choix_b = models.CharField(max_length=200, blank=True)
    choix_c = models.CharField(max_length=200, blank=True)
    choix_d = models.CharField(max_length=200, blank=True)
    bonne_reponse = models.CharField(max_length=200)
    points = models.IntegerField(default=2)
    ordre = models.IntegerField(default=0)

    class Meta:
        ordering = ['ordre']

    def __str__(self):
        return self.question[:50]


class ResultatExamen(models.Model):
    etudiant = models.ForeignKey(User, on_delete=models.CASCADE, related_name='resultats_examens')
    examen = models.ForeignKey(ExamenBlanc, on_delete=models.CASCADE, related_name='resultats')
    score = models.FloatField(default=0)
    note_sur_20 = models.FloatField(default=0)
    temps_pris = models.IntegerField(default=0)  # en secondes
    date_passage = models.DateTimeField(auto_now_add=True)
    termine = models.BooleanField(default=False)

    class Meta:
        unique_together = ['etudiant', 'examen']

    def __str__(self):
        return f"{self.etudiant} — {self.examen} — {self.note_sur_20}/20"

    