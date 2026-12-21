package fr.capvae

import android.app.Application
import android.content.Intent
import android.net.Uri
import android.provider.OpenableColumns
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import fr.capvae.data.Etat
import fr.capvae.data.Note
import fr.capvae.data.Objectif
import fr.capvae.data.Seance
import fr.capvae.data.SeanceEnCours
import fr.capvae.data.Store
import fr.capvae.docx.DocxReader
import fr.capvae.logic.Jeu
import fr.capvae.notif.Rappels
import fr.capvae.update.MiseAJour
import fr.capvae.update.Version
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File
import java.time.LocalDate

class AppViewModel(app: Application) : AndroidViewModel(app) {
    private val store = Store.get(app)
    val etat: StateFlow<Etat> = store.etat

    /** Message court à afficher (snackbar). */
    val message = MutableStateFlow<String?>(null)
    val nouvelleVersion = MutableStateFlow<Version?>(null)
    val telechargement = MutableStateFlow<Float?>(null)

    fun aujourdHui(): LocalDate = LocalDate.now()

    fun auDemarrage() {
        store.maj { Jeu.preparerSemaine(it, aujourdHui()) }
        relireDocument(silencieux = true)
        val e = etat.value
        if (System.currentTimeMillis() - e.dernierControleMaj > 6 * 3600_000L) verifierMaj(silencieux = true)
    }

    // ---------- Livret Word ----------

    private fun fichierCopie() = File(getApplication<Application>().filesDir, "livret.docx")

    /** Fichier choisi dans le sélecteur (accès conservé) ou reçu par « Partager ». */
    fun choisirDocument(uri: Uri, persistant: Boolean) {
        val ctx = getApplication<Application>()
        if (persistant) runCatching {
            ctx.contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)
        }
        val nom = runCatching {
            ctx.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { c ->
                if (c.moveToFirst()) c.getString(0) else null
            }
        }.getOrNull() ?: "livret.docx"
        viewModelScope.launch {
            val ok = withContext(Dispatchers.IO) {
                runCatching {
                    // Copie locale : sert si l'accès au fichier d'origine se perd.
                    ctx.contentResolver.openInputStream(uri)!!.use { input -> fichierCopie().outputStream().use { input.copyTo(it) } }
                }.isSuccess
            }
            if (!ok) {
                message.value = "Impossible d'ouvrir ce fichier."
                return@launch
            }
            store.maj { it.copy(docUri = if (persistant) uri.toString() else null, docNom = nom) }
            lireCopie(silencieux = false)
        }
    }

    /** Relit le fichier d'origine si on y a encore accès, sinon la dernière copie. */
    fun relireDocument(silencieux: Boolean = false) {
        val ctx = getApplication<Application>()
        val uri = etat.value.docUri
        viewModelScope.launch {
            if (uri != null) withContext(Dispatchers.IO) {
                runCatching {
                    ctx.contentResolver.openInputStream(Uri.parse(uri))!!.use { input -> fichierCopie().outputStream().use { input.copyTo(it) } }
                }
            }
            lireCopie(silencieux)
        }
    }

    private suspend fun lireCopie(silencieux: Boolean) {
        val f = fichierCopie()
        if (!f.exists()) return
        val lecture = withContext(Dispatchers.IO) { runCatching { f.inputStream().use { DocxReader.lire(it) } } }
        lecture.onSuccess { l ->
            val avant = etat.value.cadres.values.sumOf { it.caracteres }
            store.maj { Jeu.appliquerLecture(it, l.caracteres, System.currentTimeMillis()) }
            val apres = etat.value.cadres.values.sumOf { it.caracteres }
            if (!silencieux) {
                message.value = when {
                    l.cadresReperes == 0 -> "Aucun cadre « Exemple » trouvé. Est-ce bien le modèle officiel du livret 2 ?"
                    apres > avant -> "Livret relu : +${apres - avant} caractères. ${l.cadresReperes} cadres repérés."
                    else -> "Livret relu : ${l.cadresReperes} cadres repérés."
                }
            }
        }.onFailure { if (!silencieux) message.value = it.message ?: "Lecture impossible." }
    }

    // ---------- Séances ----------

    fun demarrerSeance(dureeMin: Int?, cadreId: String?) {
        val maintenant = System.currentTimeMillis()
        store.maj { it.copy(enCours = SeanceEnCours(maintenant, dureeMin, cadreId)) }
        dureeMin?.let { Rappels.planifierFinSeance(getApplication(), it * 60_000L) }
    }

    fun ecouleMs(s: SeanceEnCours, maintenant: Long = System.currentTimeMillis()): Long =
        (s.pauseDepuis ?: maintenant) - s.debut - s.pauseCumulMs

    fun pause() {
        val s = etat.value.enCours ?: return
        if (s.pauseDepuis != null) {
            val cumul = s.pauseCumulMs + (System.currentTimeMillis() - s.pauseDepuis)
            val reprise = s.copy(pauseDepuis = null, pauseCumulMs = cumul)
            store.maj { it.copy(enCours = reprise) }
            reprise.dureeMin?.let { Rappels.planifierFinSeance(getApplication(), it * 60_000L - ecouleMs(reprise)) }
        } else {
            store.maj { it.copy(enCours = s.copy(pauseDepuis = System.currentTimeMillis())) }
            Rappels.annulerFinSeance(getApplication())
        }
    }

    fun changerCadre(cadreId: String?) {
        val s = etat.value.enCours ?: return
        store.maj { it.copy(enCours = s.copy(cadreId = cadreId, question = 0)) }
    }

    fun autreQuestion() {
        val s = etat.value.enCours ?: return
        store.maj { it.copy(enCours = s.copy(question = s.question + 1)) }
    }

    /** Termine la séance ; renvoie le nombre de minutes enregistrées. */
    fun terminerSeance(ressenti: String?): Int {
        val s = etat.value.enCours ?: return 0
        val minutes = (ecouleMs(s) / 60_000L).toInt().let { m -> s.dureeMin?.let { m.coerceAtMost(it) } ?: m }
        Rappels.annulerFinSeance(getApplication())
        store.maj {
            it.copy(
                enCours = null,
                seances = if (minutes >= 1) it.seances + Seance(s.debut, minutes, s.cadreId, ressenti) else it.seances,
            )
        }
        relireDocument(silencieux = false)
        return minutes
    }

    fun annulerSeance() {
        Rappels.annulerFinSeance(getApplication())
        store.maj { it.copy(enCours = null) }
    }

    // ---------- Objectifs ----------

    private fun majSemaine(f: (List<Objectif>) -> List<Objectif>) {
        val debut = Jeu.lundi(aujourdHui()).toString()
        store.maj { e ->
            e.copy(semaines = e.semaines.map { if (it.debut == debut) it.copy(objectifs = f(it.objectifs)) else it })
        }
    }

    fun basculerObjectif(id: String) = majSemaine { l -> l.map { if (it.id == id) it.copy(faitManuel = !it.faitManuel) else it } }
    fun supprimerObjectif(id: String) = majSemaine { l -> l.filter { it.id != id } }
    fun ajouterObjectif(o: Objectif) = majSemaine { l -> if (l.any { it.id == o.id }) l else l + o }
    fun reproposerObjectifs() = majSemaine { Jeu.suggerer(etat.value, Jeu.lundi(aujourdHui())) }

    fun utiliserJoker() {
        if (Jeu.jokersDisponibles(etat.value) <= 0) return
        val debut = Jeu.lundi(aujourdHui()).toString()
        store.maj { e -> e.copy(semaines = e.semaines.map { if (it.debut == debut) it.copy(joker = true) else it }) }
        message.value = "Joker utilisé : ta série de semaines est protégée."
    }

    // ---------- Cadres, notes, réglages ----------

    fun basculerRedige(id: String) = store.maj { e ->
        val c = Jeu.etatCadre(e, id)
        val nouveau = c.copy(redigeManuel = !c.redigeManuel)
        val date = if (Jeu.estRedige(nouveau)) (c.redigeLe ?: System.currentTimeMillis()) else null
        e.copy(cadres = e.cadres + (id to nouveau.copy(redigeLe = date)))
    }

    fun basculerNonConcerne(code: String) = store.maj { e ->
        val ids = fr.capvae.model.Referentiel.cadres.filter { it.competence?.code == code }.map { it.id }
        val nc = ids.all { Jeu.etatCadre(e, it).nonConcerne }
        e.copy(cadres = e.cadres + ids.associateWith { Jeu.etatCadre(e, it).copy(nonConcerne = !nc) })
    }

    fun ajouterNote(texte: String, competence: String?) {
        if (texte.isBlank()) return
        store.maj { it.copy(notes = it.notes + Note(System.currentTimeMillis(), System.currentTimeMillis(), competence, texte.trim())) }
    }

    fun supprimerNote(id: Long) = store.maj { e -> e.copy(notes = e.notes.filter { it.id != id }) }

    fun basculerJalon(j: String) = store.maj { e -> e.copy(jalons = if (j in e.jalons) e.jalons - j else e.jalons + j) }

    fun reglages(f: (Etat) -> Etat) = store.maj(f)

    fun terminerAccueil(prenom: String, dateDepot: String?) {
        store.maj { it.copy(prenom = prenom.trim(), dateDepot = dateDepot, accueilFait = true) }
        store.maj { e ->
            // Les objectifs de la semaine tiennent compte de la date de dépôt saisie.
            val debut = Jeu.lundi(aujourdHui()).toString()
            e.copy(semaines = e.semaines.map { if (it.debut == debut) it.copy(objectifs = Jeu.suggerer(e, Jeu.lundi(aujourdHui()))) else it })
        }
    }

    // ---------- Mises à jour ----------

    fun verifierMaj(silencieux: Boolean) {
        viewModelScope.launch {
            val v = runCatching { MiseAJour.verifier() }.getOrNull()
            store.maj { it.copy(dernierControleMaj = System.currentTimeMillis()) }
            nouvelleVersion.value = v
            if (!silencieux) message.value = if (v == null) "Tu as la dernière version (${BuildConfig.VERSION_NAME})." else "Version ${v.nom} disponible."
        }
    }

    fun installerMaj() {
        val v = nouvelleVersion.value ?: return
        val ctx = getApplication<Application>()
        if (!MiseAJour.peutInstaller(ctx)) {
            message.value = "Autorise Cap VAE à installer ses mises à jour, puis réessaie."
            MiseAJour.ouvrirAutorisation(ctx)
            return
        }
        viewModelScope.launch {
            telechargement.value = 0f
            runCatching { MiseAJour.installer(ctx, v) { p -> telechargement.value = p } }
                .onFailure { message.value = it.message ?: "Mise à jour impossible." }
            telechargement.value = null
        }
    }
}
