from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from .models import *


class InscriptionForm(UserCreationForm):
    first_name = forms.CharField(label="Prénom", max_length=100)
    last_name = forms.CharField(label="Nom", max_length=100)
    email = forms.EmailField(label="Email")
    telephone = forms.CharField(label="Téléphone", max_length=20)
    niveau = forms.ChoiceField(label="Niveau scolaire", choices=[
        ('4eme', '4ème'),
        ('3eme', '3ème'),
        ('2nde_s', '2nde S'),
        ('1ere_s', '1ère S'),
        ('ts', 'Terminale S'),
    ])

    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'username', 'email',
                  'telephone', 'niveau', 'password1', 'password2']


class ConnexionForm(AuthenticationForm):
    pass


class CoursForm(forms.ModelForm):
    class Meta:
        model = Cours
        fields = ['titre', 'description', 'matiere', 'niveau', 'ordre']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
        }


class LeconForm(forms.ModelForm):
    class Meta:
        model = Lecon
        fields = ['titre', 'contenu', 'video_url',
                  'fichier_pdf', 'lien_direct',
                  'date_cours_direct', 'ordre']
        widgets = {
            'contenu': forms.Textarea(attrs={'rows': 6}),
            'date_cours_direct': forms.DateTimeInput(
                attrs={'type': 'datetime-local'}
            ),
        }


class ExerciceForm(forms.ModelForm):
    class Meta:
        model = Exercice
        fields = ['question', 'choix_a', 'choix_b', 'choix_c', 'choix_d',
                  'bonne_reponse', 'explication']
        widgets = {
            'question': forms.Textarea(attrs={'rows': 3}),
            'explication': forms.Textarea(attrs={'rows': 3}),
        }


class ProfilForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email', 'telephone', 'niveau', 'photo']