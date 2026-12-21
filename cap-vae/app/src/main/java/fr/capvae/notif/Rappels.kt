package fr.capvae.notif

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import fr.capvae.MainActivity
import fr.capvae.R
import fr.capvae.data.Store
import fr.capvae.logic.Jeu
import java.time.DayOfWeek
import java.time.LocalDate
import java.time.LocalTime
import java.util.concurrent.TimeUnit

object Rappels {
    const val CANAL_RAPPELS = "rappels"
    const val CANAL_SEANCE = "seance"
    private const val ID_RAPPEL = 1
    private const val ID_SEANCE = 2

    fun creerCanaux(context: Context) {
        val nm = context.getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(NotificationChannel(CANAL_RAPPELS, "Rappels d'écriture", NotificationManager.IMPORTANCE_DEFAULT))
        nm.createNotificationChannel(NotificationChannel(CANAL_SEANCE, "Fin de séance", NotificationManager.IMPORTANCE_HIGH))
    }

    /** Vérifie toutes les heures s'il faut envoyer un rappel. */
    fun planifier(context: Context) {
        WorkManager.getInstance(context).enqueueUniquePeriodicWork(
            "rappels",
            ExistingPeriodicWorkPolicy.KEEP,
            PeriodicWorkRequestBuilder<RappelWorker>(1, TimeUnit.HOURS).build(),
        )
    }

    fun planifierFinSeance(context: Context, dansMs: Long) {
        WorkManager.getInstance(context).enqueueUniqueWork(
            "fin-seance",
            ExistingWorkPolicy.REPLACE,
            OneTimeWorkRequestBuilder<FinSeanceWorker>().setInitialDelay(dansMs.coerceAtLeast(0), TimeUnit.MILLISECONDS).build(),
        )
    }

    fun annulerFinSeance(context: Context) {
        WorkManager.getInstance(context).cancelUniqueWork("fin-seance")
        NotificationManagerCompat.from(context).cancel(ID_SEANCE)
    }

    fun notifier(context: Context, canal: String, id: Int, titre: String, texte: String) {
        if (Build.VERSION.SDK_INT >= 33 &&
            ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
        ) return
        val pi = PendingIntent.getActivity(
            context, id, Intent(context, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )
        val n = NotificationCompat.Builder(context, canal)
            .setSmallIcon(R.drawable.ic_notif)
            .setContentTitle(titre)
            .setContentText(texte)
            .setStyle(NotificationCompat.BigTextStyle().bigText(texte))
            .setContentIntent(pi)
            .setAutoCancel(true)
            .build()
        NotificationManagerCompat.from(context).notify(id, n)
    }

    /**
     * Au plus 3 rappels par semaine : lundi (objectifs), jeudi soir si elle a pris du retard,
     * dimanche après-midi si la semaine n'est pas validée. Renvoie (clé, titre, texte).
     */
    fun choisirRappel(context: Context, maintenant: LocalTime, aujourdHui: LocalDate): Triple<String, String, String>? {
        val etat = Store.get(context).etat.value
        if (!etat.rappelsActifs || !etat.accueilFait) return null
        val prenom = etat.prenom.ifBlank { null }?.let { " $it" } ?: ""
        val semaine = Jeu.semaineCourante(etat, aujourdHui)
        val obligatoires = semaine?.objectifs?.filter { !it.bonus }.orEmpty()
        val faits = if (semaine == null) 0 else obligatoires.count { Jeu.progression(etat, semaine, it).fait }
        val validee = semaine != null && (Jeu.estValidee(etat, semaine) || semaine.joker)
        val serie = Jeu.serie(etat, aujourdHui.minusWeeks(1))

        if (aujourdHui.dayOfWeek == DayOfWeek.MONDAY && maintenant.hour >= 9) {
            val texte = if (serie > 0) "Ta série en est à ${pluriel(serie, "semaine")}. Tes objectifs de la semaine t'attendent."
            else "Tes objectifs de la semaine t'attendent. Un petit pas suffit pour démarrer."
            return Triple("lundi-$aujourdHui", "Nouvelle semaine$prenom", texte)
        }
        if (aujourdHui.dayOfWeek == DayOfWeek.THURSDAY && maintenant.hour >= etat.rappelHeure &&
            !validee && obligatoires.isNotEmpty() && faits * 2 < obligatoires.size
        ) {
            return Triple("jeudi-$aujourdHui", "On fait le point$prenom ?",
                "$faits objectif${if (faits > 1) "s" else ""} sur ${obligatoires.size} cette semaine. Une séance de 25 min ce soir ou ce week-end, et c'est reparti.")
        }
        if (aujourdHui.dayOfWeek == DayOfWeek.SUNDAY && maintenant.hour >= 15 && !validee && obligatoires.isNotEmpty()) {
            val reste = obligatoires.size - faits
            val titre = if (serie > 0) "Ta série de ${pluriel(serie, "semaine")} est en danger" else "Dernier jour de la semaine"
            val joker = if (Jeu.jokersDisponibles(etat) > 0) " Tu peux aussi utiliser un joker." else ""
            return Triple("dimanche-$aujourdHui", titre,
                "Il te reste $reste objectif${if (reste > 1) "s" else ""} pour valider ta semaine.$joker")
        }
        return null
    }

    private fun pluriel(n: Int, mot: String) = "$n $mot${if (n > 1) "s" else ""}"

    fun verifier(context: Context) {
        val prefs = context.getSharedPreferences("rappels", Context.MODE_PRIVATE)
        val (cle, titre, texte) = choisirRappel(context, LocalTime.now(), LocalDate.now()) ?: return
        if (prefs.getBoolean(cle, false)) return
        notifier(context, CANAL_RAPPELS, ID_RAPPEL, titre, texte)
        prefs.edit().putBoolean(cle, true).apply()
    }

    fun finSeance(context: Context) {
        notifier(context, CANAL_SEANCE, ID_SEANCE, "Séance terminée", "Bravo ! Ouvre Cap VAE pour enregistrer ta séance.")
    }
}

class RappelWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        Rappels.verifier(applicationContext)
        return Result.success()
    }
}

class FinSeanceWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        if (Store.get(applicationContext).etat.value.enCours != null) Rappels.finSeance(applicationContext)
        return Result.success()
    }
}
