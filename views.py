from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.http import JsonResponse
from .models import *
from .forms import *


def notifier_etudiants(sujet, message, matiere=None, lien=None):
    """Envoie une notification à tous les étudiants abonnés"""
    from .models import Notification
    
    if matiere:
        # Notifier seulement les étudiants abonnés à cette matière
        etudiants = User.objects.filter(
            role='etudiant',
            abonnements__matiere=matiere,
            abonnements__paye=True,
            est_bloque=False
        ).distinct()
    else:
        # Notifier tous les étudiants
        etudiants = User.objects.filter(role='etudiant', est_bloque=False)
    
    prof = User.objects.filter(role='professeur').first()
    
    for etudiant in etudiants:
        Notification.objects.create(
            destinataire=etudiant,
            expediteur=prof,
            sujet=sujet,
            message=message,
            lien=lien
            
             
        )


# ─── PAGE D'ACCUEIL ───────────────────────────────────────
def accueil(request):
    matieres = Matiere.objects.all()
    cours = Cours.objects.all()[:6]
    return render(request, 'accueil.html', {
        'matieres': matieres,
        'cours': cours
    })


# ─── INSCRIPTION ──────────────────────────────────────────
def inscription(request):
    if request.method == 'POST':
        form = InscriptionForm(request.POST, request.FILES)
        if form.is_valid():
            user = form.save(commit=False)
            user.role = 'etudiant'
            user.save()
            login(request, user)
            messages.success(request, "Compte créé avec succès ! Bienvenue 🎉")
            return redirect('dashboard')
    else:
        form = InscriptionForm()
    return render(request, 'inscription.html', {'form': form})


# ─── CONNEXION ────────────────────────────────────────────
def connexion(request):
    if request.method == 'POST':
        form = ConnexionForm(data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f"Bienvenue {user.get_full_name()} !")
            if user.role == 'professeur':
                return redirect('dashboard_prof')
            return redirect('dashboard')
    else:
        form = ConnexionForm()
    return render(request, 'connexion.html', {'form': form})


# ─── DÉCONNEXION ──────────────────────────────────────────
@login_required
def deconnexion(request):
    logout(request)
    return redirect('accueil')


# ─── DASHBOARD ÉTUDIANT ───────────────────────────────────
# ─── DASHBOARD ÉTUDIANT ───────────────────────────────────
@login_required
def dashboard(request):
    # Rediriger le prof vers son dashboard
    if request.user.role == 'professeur':
        return redirect('dashboard_prof')
    
    etudiant = request.user
    abonnements = Abonnement.objects.filter(etudiant=etudiant, paye=True)
    progressions = Progression.objects.filter(etudiant=etudiant, terminee=True)
    matieres_abonnees = [a.matiere for a in abonnements if a.est_actif()]
    return render(request, 'dashboard.html', {
        'abonnements': abonnements,
        'progressions': progressions,
        'matieres_abonnees': matieres_abonnees,
    })


# ─── DASHBOARD PROFESSEUR ─────────────────────────────────
@login_required
def dashboard_prof(request):
    if request.user.role != 'professeur':
        return redirect('dashboard')
    cours = Cours.objects.filter(professeur=request.user)
    etudiants = User.objects.filter(role='etudiant')
    abonnements = Abonnement.objects.filter(paye=True)
    return render(request, 'dashboard_prof.html', {
        'cours': cours,
        'etudiants': etudiants,
        'abonnements': abonnements,
    })


# ─── LISTE DES COURS ──────────────────────────────────────
from django.utils import timezone
from datetime import timedelta

@login_required
def liste_cours(request):
    matiere_id = request.GET.get('matiere')
    niveau = request.GET.get('niveau')
    cours = Cours.objects.all()
    if matiere_id:
        cours = cours.filter(matiere_id=matiere_id)
    if niveau:
        cours = cours.filter(niveau=niveau)
    matieres = Matiere.objects.all()

    # Cours créés dans les 7 derniers jours
    date_limite = timezone.now() - timedelta(days=7)
    cours_nouveaux_ids = list(Cours.objects.filter(
        date_creation__gte=date_limite
    ).values_list('id', flat=True))

    return render(request, 'liste_cours.html', {
        'cours': cours,
        'matieres': matieres,
        'niveau_choices': Cours.NIVEAU_CHOICES,
        'cours_nouveaux_ids': cours_nouveaux_ids,
    })


# ─── DÉTAIL D'UN COURS ────────────────────────────────────
@login_required
def detail_cours(request, cours_id):
    cours = get_object_or_404(Cours, id=cours_id)
    lecons = cours.lecons.all()
    messages_forum = cours.messages.filter(parent=None)

    # Vérifier si l'étudiant est abonné
    abonne = False
    if request.user.role == 'etudiant':
        abonne = Abonnement.objects.filter(
            etudiant=request.user,
            matiere=cours.matiere,
            paye=True
        ).exists()
        abonnements = Abonnement.objects.filter(
            etudiant=request.user,
            matiere=cours.matiere,
            paye=True
        )
        for a in abonnements:
            if not a.est_actif():
                abonne = False

    if request.user.role == 'professeur':
        abonne = True

    return render(request, 'detail_cours.html', {
        'cours': cours,
        'lecons': lecons,
        'messages_forum': messages_forum,
        'abonne': abonne,
    })


# ─── DÉTAIL D'UNE LEÇON ───────────────────────────────────
@login_required
def detail_lecon(request, lecon_id):
    lecon = get_object_or_404(Lecon, id=lecon_id)
    cours = lecon.cours
    exercices = lecon.exercices.all()

    if request.user.role == 'etudiant':
        abonnement_actif = Abonnement.objects.filter(
            etudiant=request.user,
            matiere=cours.matiere,
            paye=True
        ).first()
        if not abonnement_actif or not abonnement_actif.est_actif():
            messages.error(request, "⛔ Vous devez payer pour accéder à cette leçon !")
            return redirect('abonnement', matiere_id=cours.matiere.id)

    progression, created = Progression.objects.get_or_create(
        etudiant=request.user,
        lecon=lecon
    )

    reponses_existantes = ReponseExercice.objects.filter(
        etudiant=request.user,
        exercice__in=exercices
    )
    resultats = [
        {
            'exercice': r.exercice,
            'reponse': r.reponse_donnee,
            'correct': r.est_correcte,
            'note': r.note,
            'commentaire': r.commentaire_prof,
            'corrige': r.corrige_par_prof,
        }
        for r in reponses_existantes
    ]

    if request.method == 'POST':
        resultats = []
        total_points = 0
        points_obtenus = 0

        for exercice in exercices:
            reponse = request.POST.get(f'exercice_{exercice.id}')
            if reponse:
                total_points += exercice.points

                if exercice.type_exercice in ['qcm', 'vrai_faux']:
                    est_correcte = reponse == exercice.bonne_reponse
                    note = exercice.points if est_correcte else 0
                    corrige = True
                    if est_correcte:
                        points_obtenus += exercice.points
                else:
                    est_correcte = None
                    note = 0
                    corrige = False

                ReponseExercice.objects.update_or_create(
                    etudiant=request.user,
                    exercice=exercice,
                    defaults={
                        'reponse_donnee': reponse,
                        'est_correcte': est_correcte,
                        'note': note,
                        'corrige_par_prof': corrige,
                    }
                )
                resultats.append({
                    'exercice': exercice,
                    'reponse': reponse,
                    'correct': est_correcte,
                    'note': note,
                    'commentaire': '',
                    'corrige': corrige,
                })

        if total_points > 0:
            note_finale = round((points_obtenus / total_points) * 20, 2)
        else:
            note_finale = 0

        progression.terminee = True
        progression.date_completion = timezone.now()
        progression.save()

        if total_points > 0:
            messages.success(request, f"Leçon terminée ! Votre note : {note_finale}/20 🎉")
        else:
            messages.success(request, "Leçon terminée ! Bravo 🎉")

        return redirect('detail_lecon', lecon_id=lecon_id)

    return render(request, 'detail_lecon.html', {
        'lecon': lecon,
        'cours': cours,
        'exercices': exercices,
        'progression': progression,
        'resultats': resultats,
    })


@login_required
def corriger_reponse(request, reponse_id):
    if request.user.role != 'professeur':
        return redirect('dashboard')

    reponse = get_object_or_404(ReponseExercice, id=reponse_id)

    if request.method == 'POST':
        note = request.POST.get('note', 0)
        commentaire = request.POST.get('commentaire', '')
        est_correcte = float(note) >= (reponse.exercice.points / 2)

        reponse.note = note
        reponse.commentaire_prof = commentaire
        reponse.est_correcte = est_correcte
        reponse.corrige_par_prof = True
        reponse.save()


        # Notifier l'étudiant
        Notification.objects.create(
            destinataire=reponse.etudiant,
            expediteur=request.user,
            sujet='✏️ Exercice corrigé !',
            message=f'Votre réponse à l\'exercice "{reponse.exercice.question[:50]}..." a été corrigée. Note : {note}/{reponse.exercice.points}. {commentaire}',
            lien=f'/lecon/{reponse.exercice.lecon.id}/'
            
        )

        messages.success(request, "✅ Réponse corrigée et étudiant notifié !")
        return redirect('detail_etudiant', etudiant_id=reponse.etudiant.id)

    return render(request, 'corriger_reponse.html', {'reponse': reponse})

# ─── ABONNEMENT ───────────────────────────────────────────
@login_required
def abonnement(request, matiere_id):
    matiere = get_object_or_404(Matiere, id=matiere_id)
    niveau = request.user.niveau  # Niveau de l'étudiant

    abonnement_existant = Abonnement.objects.filter(
        etudiant=request.user,
        matiere=matiere,
        paye=True
    ).first()

    if abonnement_existant and abonnement_existant.est_actif():
        messages.info(request, "Vous êtes déjà abonné à cette matière !")
        return redirect('liste_cours')

    if request.method == 'POST':
        telephone = request.POST.get('telephone')
        reference = request.POST.get('reference')
        moyen = request.POST.get('moyen_paiement')

        ab, created = Abonnement.objects.get_or_create(
            etudiant=request.user,
            matiere=matiere,
            defaults={'montant': matiere.prix, 'niveau': niveau}
        )
        ab.paye = True
        ab.niveau = niveau
        ab.save()

        messages.success(request,
            f"✅ Paiement confirmé ! Accès à {matiere.nom} "
            f"({request.user.get_niveau_display()}) "
            f"pour toute l'année scolaire !")
        return redirect('liste_cours')

    return render(request, 'abonnement.html', {
        'matiere': matiere,
        'abonnement_existant': abonnement_existant,
        'niveau': niveau,
    })


# ─── FORUM ────────────────────────────────────────────────
@login_required
def envoyer_message(request, cours_id):
    cours = get_object_or_404(Cours, id=cours_id)
    if request.method == 'POST':
        contenu = request.POST.get('contenu')
        parent_id = request.POST.get('parent_id')
        parent = None
        if parent_id:
            parent = get_object_or_404(MessageForum, id=parent_id)
        if contenu:
            MessageForum.objects.create(
                auteur=request.user,
                cours=cours,
                contenu=contenu,
                parent=parent
            )
    return redirect('detail_cours', cours_id=cours_id)


# ─── CRÉER UN COURS (PROF) ────────────────────────────────
@login_required
def creer_cours(request):
    if request.user.role != 'professeur':
        return redirect('dashboard')
    if request.method == 'POST':
        form = CoursForm(request.POST)
        if form.is_valid():
            cours = form.save(commit=False)
            cours.professeur = request.user
            cours.save()
            
            notifier_etudiants(
                sujet=f'📚 Nouveau cours : {cours.titre}',
                message=f'Bonjour ! Un nouveau cours "{cours.titre}" vient d\'être publié en {cours.matiere.nom} pour le niveau {cours.get_niveau_display()}. Connectez-vous pour y accéder !',
                lien=f'/cours/{cours.id}/',
                matiere=cours.matiere
                
                
            )
            
            messages.success(request, "✅ Cours créé et étudiants notifiés !")
            return redirect('dashboard_prof')
    else:
        form = CoursForm()
    return render(request, 'creer_cours.html', {'form': form})

    

# ── CRÉER UNE LEÇON (PROF) ────────────────────────────────
@login_required
def creer_lecon(request, cours_id):
    if request.user.role != 'professeur':
        return redirect('dashboard')
    cours = get_object_or_404(Cours, id=cours_id)
    if request.method == 'POST':
        form = LeconForm(request.POST, request.FILES)
        if form.is_valid():
            lecon = form.save(commit=False)
            lecon.cours = cours
            # Convertir lien YouTube en embed
            video_url = lecon.video_url
            if video_url:
                if 'watch?v=' in video_url:
                    video_id = video_url.split('watch?v=')[1].split('&')[0]
                    lecon.video_url = f'https://www.youtube.com/embed/{video_id}'
                elif 'youtu.be/' in video_url:
                    video_id = video_url.split('youtu.be/')[1].split('?')[0]
                    lecon.video_url = f'https://www.youtube.com/embed/{video_id}'
                elif 'youtube.com/shorts/' in video_url:
                    video_id = video_url.split('shorts/')[1].split('?')[0]
                    lecon.video_url = f'https://www.youtube.com/embed/{video_id}'
            lecon.save()

            notifier_etudiants(
                sujet=f'📖 Nouvelle leçon : {lecon.titre}',
                message=f'Bonjour ! Une nouvelle leçon "{lecon.titre}" a été ajoutée dans le cours "{cours.titre}". Connectez-vous pour la découvrir !',
                lien=f'/lecon/{lecon.id}/',
                matiere=cours.matiere
            )

            messages.success(request, "✅ Leçon créée et étudiants notifiés !")
            return redirect('detail_cours', cours_id=cours_id)
    else:
        form = LeconForm()
    return render(request, 'creer_lecon.html', {'form': form, 'cours': cours})

# ─── CRÉER UN EXERCICE (PROF) ─────────────────────────────
@login_required
def creer_exercice(request, lecon_id):
    if request.user.role != 'professeur':
        return redirect('dashboard')
    lecon = get_object_or_404(Lecon, id=lecon_id)

    if request.method == 'POST':
        type_exercice = request.POST.get('type_exercice', 'qcm')
        question = request.POST.get('question', '')
        points = request.POST.get('points', 1)
        explication = request.POST.get('explication', '')

        # Bonne réponse selon le type
        if type_exercice == 'vrai_faux':
            bonne_reponse = request.POST.get('bonne_reponse_vf', '')
        else:
            bonne_reponse = request.POST.get('bonne_reponse', '')

        exercice = Exercice(
            lecon=lecon,
            type_exercice=type_exercice,
            question=question,
            choix_a=request.POST.get('choix_a', ''),
            choix_b=request.POST.get('choix_b', ''),
            choix_c=request.POST.get('choix_c', ''),
            choix_d=request.POST.get('choix_d', ''),
            bonne_reponse=bonne_reponse,
            reponse_attendue=request.POST.get('reponse_attendue', ''),
            explication=explication,
            points=points,
        )

        # Fichier PDF
        if 'fichier_pdf' in request.FILES:
            exercice.fichier_pdf = request.FILES['fichier_pdf']

        exercice.save()

        notifier_etudiants(
            sujet=f'✏️ Nouvel exercice disponible !',
            message=f'Bonjour ! Un nouvel exercice a été ajouté dans la leçon "{lecon.titre}" du cours "{lecon.cours.titre}". Connectez-vous pour le faire !',
            lien=f'/lecon/{lecon.id}/',
            matiere=lecon.cours.matiere
        )

        messages.success(request, "✅ Exercice ajouté et étudiants notifiés !")
        return redirect('detail_cours', cours_id=lecon.cours.id)

    return render(request, 'creer_exercice.html', {'lecon': lecon})

# ─── PROFIL ───────────────────────────────────────────────
@login_required
def profil(request):
    if request.method == 'POST':
        form = ProfilForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Profil mis à jour ✅")
            return redirect('profil')
    else:
        form = ProfilForm(instance=request.user)
    progressions = Progression.objects.filter(etudiant=request.user, terminee=True).count()
    return render(request, 'profil.html', {'form': form, 'progressions': progressions})

# ── MODIFIER UN COURS (PROF) ──────────────────────────────
@login_required
def modifier_cours(request, cours_id):
    if request.user.role != 'professeur':
        return redirect('dashboard')
    cours = get_object_or_404(Cours, id=cours_id)
    if request.method == 'POST':
        form = CoursForm(request.POST, instance=cours)
        if form.is_valid():
            form.save()
            messages.success(request, "Cours modifié avec succès !")
            return redirect('dashboard_prof')
    else:
        form = CoursForm(instance=cours)
    return render(request, 'modifier_cours.html', {'form': form, 'cours': cours})


# ── SUPPRIMER UN COURS (PROF) ─────────────────────────────
@login_required
def supprimer_cours(request, cours_id):
    if request.user.role != 'professeur':
        return redirect('dashboard')
    cours = get_object_or_404(Cours, id=cours_id)
    if request.method == 'POST':
        cours.delete()
        messages.success(request, "Cours supprimé !")
        return redirect('dashboard_prof')
    return render(request, 'supprimer_cours.html', {'cours': cours})


# ── MODIFIER UNE LEÇON (PROF) ─────────────────────────────
@login_required
def modifier_lecon(request, lecon_id):
    if request.user.role != 'professeur':
        return redirect('dashboard')
    lecon = get_object_or_404(Lecon, id=lecon_id)
    if request.method == 'POST':
        form = LeconForm(request.POST, request.FILES, instance=lecon)
        if form.is_valid():
            lecon = form.save(commit=False)
            video_url = lecon.video_url
            if video_url:
                if 'watch?v=' in video_url:
                    video_id = video_url.split('watch?v=')[1].split('&')[0]
                    lecon.video_url = f'https://www.youtube.com/embed/{video_id}'
                elif 'youtu.be/' in video_url:
                    video_id = video_url.split('youtu.be/')[1].split('?')[0]
                    lecon.video_url = f'https://www.youtube.com/embed/{video_id}'
            elif 'youtube.com/shorts/' in video_url:
                    video_id = video_url.split('shorts/')[1].split('?')[0]
                    lecon.video_url = f'https://www.youtube.com/embed/{video_id}'
            lecon.save()
            messages.success(request, "Leçon modifiée avec succès !")
            return redirect('detail_cours', cours_id=lecon.cours.id)
    else:
        form = LeconForm(instance=lecon)
    return render(request, 'modifier_lecon.html', {'form': form, 'lecon': lecon})


# ── SUPPRIMER UNE LEÇON (PROF) ────────────────────────────
@login_required
def supprimer_lecon(request, lecon_id):
    if request.user.role != 'professeur':
        return redirect('dashboard')
    lecon = get_object_or_404(Lecon, id=lecon_id)
    cours_id = lecon.cours.id
    if request.method == 'POST':
        lecon.delete()
        messages.success(request, "Leçon supprimée !")
        return redirect('detail_cours', cours_id=cours_id)
    return render(request, 'supprimer_lecon.html', {'lecon': lecon})

# ── GESTION ÉTUDIANTS ─────────────────────────────────────
@login_required
def gestion_etudiants(request):
    if request.user.role != 'professeur':
        return redirect('dashboard')

    etudiants = User.objects.filter(role='etudiant').order_by('-date_joined')

    # Filtrer par statut si demandé
    filtre = request.GET.get('filtre', 'tous')
    if filtre == 'paye':
        etudiants = etudiants.filter(abonnements__paye=True).distinct()
    elif filtre == 'non_paye':
        etudiants = etudiants.exclude(abonnements__paye=True).distinct()
    elif filtre == 'bloque':
        etudiants = etudiants.filter(est_bloque=True)

    # Stats
    total = User.objects.filter(role='etudiant').count()
    payes = Abonnement.objects.filter(paye=True, confirme_par_prof=True).values('etudiant').distinct().count()
    en_attente = Abonnement.objects.filter(paye=True, confirme_par_prof=False).count()
    bloques = User.objects.filter(role='etudiant', est_bloque=True).count()

    return render(request, 'gestion_etudiants.html', {
        'etudiants': etudiants,
        'filtre': filtre,
        'total': total,
        'payes': payes,
        'en_attente': en_attente,
        'bloques': bloques,
    })


# ── DÉTAIL ÉTUDIANT ───────────────────────────────────────
@login_required
def detail_etudiant(request, etudiant_id):
    if request.user.role != 'professeur':
        return redirect('dashboard')

    etudiant = get_object_or_404(User, id=etudiant_id, role='etudiant')
    abonnements = Abonnement.objects.filter(etudiant=etudiant)
    reponses = ReponseExercice.objects.filter(etudiant=etudiant)
    progressions = Progression.objects.filter(etudiant=etudiant, terminee=True)

    total_exercices = reponses.count()
    correctes = reponses.filter(est_correcte=True).count()
    pourcentage = round((correctes / total_exercices * 100)) if total_exercices > 0 else 0

    reponses_a_corriger = ReponseExercice.objects.filter(
        etudiant=etudiant,
        corrige_par_prof=False,
        reponse_donnee__isnull=False
    ).exclude(reponse_donnee='')

    return render(request, 'detail_etudiant.html', {
        'etudiant': etudiant,
        'abonnements': abonnements,
        'progressions': progressions,
        'total_exercices': total_exercices,
        'correctes': correctes,
        'pourcentage': pourcentage,
        'reponses_a_corriger': reponses_a_corriger,
    })


# ── CONFIRMER PAIEMENT ────────────────────────────────────
@login_required
def confirmer_paiement(request, abonnement_id):
    if request.user.role != 'professeur':
        return redirect('dashboard')

    ab = get_object_or_404(Abonnement, id=abonnement_id)
    ab.paye = True
    ab.confirme_par_prof = True
    ab.save()
    messages.success(request, f"✅ Paiement de {ab.etudiant.get_full_name()} confirmé !")
    return redirect('detail_etudiant', etudiant_id=ab.etudiant.id)


# ── REFUSER PAIEMENT ──────────────────────────────────────
@login_required
def refuser_paiement(request, abonnement_id):
    if request.user.role != 'professeur':
        return redirect('dashboard')

    ab = get_object_or_404(Abonnement, id=abonnement_id)
    ab.paye = False
    ab.confirme_par_prof = False
    ab.save()
    messages.warning(request, f"❌ Paiement de {ab.etudiant.get_full_name()} refusé !")
    return redirect('detail_etudiant', etudiant_id=ab.etudiant.id)


# ── BLOQUER/DÉBLOQUER ÉTUDIANT ────────────────────────────
@login_required
def bloquer_etudiant(request, etudiant_id):
    if request.user.role != 'professeur':
        return redirect('dashboard')

    etudiant = get_object_or_404(User, id=etudiant_id)
    etudiant.est_bloque = not etudiant.est_bloque
    etudiant.save()

    if etudiant.est_bloque:
        messages.warning(request, f"🔒 {etudiant.get_full_name()} est bloqué !")
    else:
        messages.success(request, f"🔓 {etudiant.get_full_name()} est débloqué !")
    return redirect('detail_etudiant', etudiant_id=etudiant_id)


# ── MODIFIER ÉTUDIANT ─────────────────────────────────────
@login_required
def modifier_etudiant(request, etudiant_id):
    if request.user.role != 'professeur':
        return redirect('dashboard')

    etudiant = get_object_or_404(User, id=etudiant_id, role='etudiant')

    if request.method == 'POST':
        etudiant.first_name = request.POST.get('first_name', etudiant.first_name)
        etudiant.last_name = request.POST.get('last_name', etudiant.last_name)
        etudiant.email = request.POST.get('email', etudiant.email)
        etudiant.telephone = request.POST.get('telephone', etudiant.telephone)
        etudiant.niveau = request.POST.get('niveau', etudiant.niveau)
        etudiant.save()
        messages.success(request, "✅ Informations modifiées !")
        return redirect('detail_etudiant', etudiant_id=etudiant_id)

    return render(request, 'modifier_etudiant.html', {'etudiant': etudiant})


# ── MESSAGE À UN ÉTUDIANT ─────────────────────────────────
@login_required
def message_etudiant(request, etudiant_id):
    if request.user.role != 'professeur':
        return redirect('dashboard')

    etudiant = get_object_or_404(User, id=etudiant_id, role='etudiant')

    if request.method == 'POST':
        sujet = request.POST.get('sujet')
        message = request.POST.get('message')

        # 1 — Notification interne sur le site
        Notification.objects.create(
            destinataire=etudiant,
            expediteur=request.user,
            sujet=sujet,
            message=message
        )

        # 2 — Email Gmail
        try:
            from django.core.mail import send_mail
            send_mail(
                subject=f'📚 SOW Academy — {sujet}',
                message=f'''
Bonjour {etudiant.get_full_name()} !

{message}

Cordialement,
M. ALIOU SOW
SOW Academy
                ''',
                from_email='sowaliou2504@gmail.com',
                recipient_list=[etudiant.email],
                fail_silently=True,
            )
        except:
            pass  # Si email échoue, la notif interne est déjà sauvegardée

        messages.success(request, f"✅ Message envoyé à {etudiant.get_full_name()} !")
        return redirect('detail_etudiant', etudiant_id=etudiant_id)

    return render(request, 'message_etudiant.html', {'etudiant': etudiant})

@login_required
def mes_notifications(request):
    notifications = Notification.objects.filter(destinataire=request.user)

    if request.GET.get('marquer_lu'):
        notifications.update(lue=True)
        return redirect('mes_notifications')

    non_lues = notifications.filter(lue=False).count()

    return render(request, 'notifications.html', {
        'notifications': notifications,
        'non_lues': non_lues,
    })
@login_required
def supprimer_notification(request, notif_id):
    notif = get_object_or_404(Notification, id=notif_id, destinataire=request.user)
    notif.delete()
    messages.success(request, "🗑️ Notification supprimée !")
    return redirect('mes_notifications')

@login_required
def supprimer_toutes_notifications(request):
    Notification.objects.filter(destinataire=request.user).delete()
    messages.success(request, "🗑️ Toutes les notifications supprimées !")
    return redirect('mes_notifications')

@login_required
def evaluation(request):
    if request.user.role != 'professeur':
        return redirect('dashboard')
    
    etudiants = User.objects.filter(role='etudiant')
    resultats = []
    
    for etudiant in etudiants:
        reponses = ReponseExercice.objects.filter(etudiant=etudiant)
        total = reponses.count()
        correctes = reponses.filter(est_correcte=True).count()
        pourcentage = round((correctes / total * 100)) if total > 0 else 0
        progressions = Progression.objects.filter(
            etudiant=etudiant, terminee=True
        ).count()
        
        resultats.append({
            'etudiant': etudiant,
            'total': total,
            'correctes': correctes,
            'pourcentage': pourcentage,
            'lecons_terminees': progressions,
        })
    
    return render(request, 'evaluation.html', {
        'resultats': resultats,
        'etudiants': etudiants,
    })

@login_required
def message_groupe(request):
    if request.user.role != 'professeur':
        return redirect('dashboard')

    if request.method == 'POST':
        sujet = request.POST.get('sujet')
        message_texte = request.POST.get('message')
        cible = request.POST.get('cible', 'tous')  # tous / abonnes / niveau

        etudiants = User.objects.filter(role='etudiant', est_bloque=False)

        if cible == 'abonnes':
            etudiants = etudiants.filter(
                abonnements__paye=True
            ).distinct()
        elif cible == 'maths':
            etudiants = etudiants.filter(
                abonnements__matiere__nom__icontains='Math',
                abonnements__paye=True
            ).distinct()
        elif cible == 'physique':
            etudiants = etudiants.filter(
                abonnements__matiere__nom__icontains='Physique',
                abonnements__paye=True
            ).distinct()

        prof = request.user
        count = 0
        for etudiant in etudiants:
            Notification.objects.create(
                destinataire=etudiant,
                expediteur=prof,
                sujet=sujet,
                message=message_texte
            )
            count += 1

        messages.success(request, f"✅ Message envoyé à {count} étudiant(s) !")
        return redirect('gestion_etudiants')

    return render(request, 'message_groupe.html')

# ─── EXAMENS BLANCS ───────────────────────────────────────

@login_required
def liste_examens(request):
    if request.user.role == 'professeur':
        examens = ExamenBlanc.objects.all().order_by('-date_creation')
    else:
        examens = ExamenBlanc.objects.filter(
            actif=True,
            niveau=request.user.niveau,
            matiere__in=[a.matiere for a in Abonnement.objects.filter(
                etudiant=request.user, paye=True
            )]
        )
    return render(request, 'liste_examens.html', {'examens': examens})


@login_required
def creer_examen(request):
    if request.user.role != 'professeur':
        return redirect('dashboard')

    if request.method == 'POST':
        examen = ExamenBlanc.objects.create(
            titre=request.POST.get('titre'),
            matiere=get_object_or_404(Matiere, id=request.POST.get('matiere')),
            niveau=request.POST.get('niveau'),
            duree_minutes=request.POST.get('duree_minutes', 60),
            actif=request.POST.get('actif') == 'on',
        )
        notifier_etudiants(
        sujet=f'📋 Nouvel examen blanc disponible !',
        message=f'Bonjour ! Un nouvel examen blanc "{examen.titre}" est disponible. Connectez-vous pour le passer !',
        matiere=examen.matiere,
        lien=f'/examens/{examen.id}/passer/'
        )
        messages.success(request, f"✅ Examen '{examen.titre}' créé ! Ajoutez maintenant les questions.")
        return redirect('ajouter_questions_examen', examen_id=examen.id)

    matieres = Matiere.objects.all()
    return render(request, 'creer_examen.html', {
        'matieres': matieres,
        'niveau_choices': User.NIVEAU_CHOICES,
    })


@login_required
def ajouter_questions_examen(request, examen_id):
    if request.user.role != 'professeur':
        return redirect('dashboard')

    examen = get_object_or_404(ExamenBlanc, id=examen_id)

    if request.method == 'POST':
        QuestionExamen.objects.create(
            examen=examen,
            question=request.POST.get('question'),
            type_question=request.POST.get('type_question', 'qcm'),
            choix_a=request.POST.get('choix_a', ''),
            choix_b=request.POST.get('choix_b', ''),
            choix_c=request.POST.get('choix_c', ''),
            choix_d=request.POST.get('choix_d', ''),
            bonne_reponse=request.POST.get('bonne_reponse') or request.POST.get('bonne_reponse_vf'),
            points=request.POST.get('points', 2),
            ordre=examen.questions.count() + 1,
        )
        messages.success(request, "✅ Question ajoutée !")
        return redirect('ajouter_questions_examen', examen_id=examen_id)

    return render(request, 'ajouter_questions_examen.html', {
        'examen': examen,
        'questions': examen.questions.all(),
    })

@login_required
def supprimer_examen(request, examen_id):
    if request.user.role != 'professeur':
        return redirect('dashboard')
    examen = get_object_or_404(ExamenBlanc, id=examen_id)
    examen.delete()
    messages.success(request, "✅ Examen supprimé !")
    return redirect('liste_examens')

@login_required
def passer_examen(request, examen_id):
    examen = get_object_or_404(ExamenBlanc, id=examen_id)
    questions = examen.questions.all()

    # Vérifier si déjà passé
    resultat_existant = ResultatExamen.objects.filter(
        etudiant=request.user, examen=examen, termine=True
    ).first()
    if resultat_existant:
        return redirect('resultat_examen', examen_id=examen_id)

    if request.method == 'POST':
        total_points = 0
        points_obtenus = 0
        temps_pris = int(request.POST.get('temps_pris', 0))

        for question in questions:
            reponse = request.POST.get(f'question_{question.id}')
            if reponse:
                total_points += question.points
                if reponse == question.bonne_reponse:
                    points_obtenus += question.points

        note_sur_20 = round((points_obtenus / total_points * 20), 2) if total_points > 0 else 0

        ResultatExamen.objects.update_or_create(
            etudiant=request.user,
            examen=examen,
            defaults={
                'score': points_obtenus,
                'note_sur_20': note_sur_20,
                'temps_pris': temps_pris,
                'termine': True,
            }
        )

        # Notifier le prof
        prof = User.objects.filter(role='professeur').first()
        if prof:
            Notification.objects.create(
                destinataire=prof,
                expediteur=request.user,
                sujet=f'📝 Examen terminé par {request.user.get_full_name()}',
                message=f'{request.user.get_full_name()} a terminé l\'examen "{examen.titre}" avec la note {note_sur_20}/20.',
                lien=f'/examens/{examen_id}/resultats/'
            )

        messages.success(request, f"✅ Examen terminé ! Votre note : {note_sur_20}/20")
        return redirect('resultat_examen', examen_id=examen_id)

    return render(request, 'passer_examen.html', {
        'examen': examen,
        'questions': questions,
    })


@login_required
def resultat_examen(request, examen_id):
    examen = get_object_or_404(ExamenBlanc, id=examen_id)
    if request.user.role == 'professeur':
        resultats = ResultatExamen.objects.filter(examen=examen).order_by('-note_sur_20')
        return render(request, 'resultats_examen_prof.html', {
            'examen': examen,
            'resultats': resultats,
        })
    else:
        resultat = get_object_or_404(ResultatExamen, etudiant=request.user, examen=examen)
        return render(request, 'resultat_examen.html', {
            'examen': examen,
            'resultat': resultat,
        })