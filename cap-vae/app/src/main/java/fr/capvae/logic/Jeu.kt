package fr.capvae.logic

import fr.capvae.data.BilanSemaine
import fr.capvae.data.Etat
import fr.capvae.data.EtatCadre
import fr.capvae.data.Objectif
import fr.capvae.data.Semaine
import fr.capvae.data.TypeObjectif
import fr.capvae.model.Cadre
import fr.capvae.model.MAX_CARACTERES
import fr.capvae.model.Referentiel
import fr.capvae.model.SEUIL_REDIGE
import java.time.DayOfWeek
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.temporal.ChronoUnit
import java.time.temporal.TemporalAdjusters
import kotlin.math.ceil
import kotlin.math.roundToInt

/** Règles du jeu : objectifs, progression, XP, séries et badges. Tout est calculé à partir de l'état. */
object Jeu {
    var zone: ZoneId = ZoneId.systemDefault()

    fun lundi(date: LocalDate): LocalDate = date.with(TemporalAdjusters.previousOrSame(DayOfWeek.MONDAY))
    fun jour(ms: Long): LocalDate = Instant.ofEpochMilli(ms).atZone(zone).toLocalDate()
    fun debutMs(date: LocalDate): Long = date.atStartOfDay(zone).toInstant().toEpochMilli()

    // ---------- Cadres ----------

    fun etatCadre(etat: Etat, id: String) = etat.cadres[id] ?: EtatCadre()

    fun estRedige(e: EtatCadre) = e.redigeManuel || e.caracteres >= SEUIL_REDIGE

    /** Cadres à remplir (hors compétences non exercées). */
    fun cadresApplicables(etat: Etat): List<Cadre> =
        Referentiel.cadres.filter { !etatCadre(etat, it.id).nonConcerne }

    fun cadresRediges(etat: Etat): List<Cadre> =
        cadresApplicables(etat).filter { estRedige(etatCadre(etat, it.id)) }

    fun cadresRestants(etat: Etat): List<Cadre> =
        cadresApplicables(etat).filter { !estRedige(etatCadre(etat, it.id)) }

    fun pourcentage(etat: Etat): Int {
        val total = cadresApplicables(etat).size
        return if (total == 0) 0 else (cadresRediges(etat).size * 100.0 / total).roundToInt()
    }

    fun progressionCadre(etat: Etat, id: String): Float {
        val e = etatCadre(etat, id)
        return if (estRedige(e)) 1f else (e.caracteres.toFloat() / SEUIL_REDIGE).coerceIn(0f, 1f)
    }

    fun tropLong(etat: Etat): List<Cadre> =
        Referentiel.cadres.filter { etatCadre(etat, it.id).caracteres > MAX_CARACTERES }

    /** Applique une lecture du Word : met à jour les caractères et la date de rédaction. */
    fun appliquerLecture(etat: Etat, caracteres: Map<String, Int>, maintenant: Long): Etat {
        val cadres = etat.cadres.toMutableMap()
        for ((id, n) in caracteres) {
            val avant = cadres[id] ?: EtatCadre()
            val apres = avant.copy(caracteres = n)
            cadres[id] = if (estRedige(apres) && avant.redigeLe == null) apres.copy(redigeLe = maintenant)
            else if (!estRedige(apres)) apres.copy(redigeLe = null) else apres
        }
        val total = cadres.values.sumOf { it.caracteres }
        return etat.copy(cadres = cadres, lectures = (etat.lectures + fr.capvae.data.Lecture(maintenant, total, caracteres.size)).takeLast(400))
    }

    // ---------- Semaines et objectifs ----------

    fun semaineCourante(etat: Etat, aujourdHui: LocalDate): Semaine? =
        etat.semaines.firstOrNull { it.debut == lundi(aujourdHui).toString() }

    /** Rythme conseillé : nombre de cadres à rédiger par semaine. */
    fun rythmeConseille(etat: Etat, aujourdHui: LocalDate): Int {
        val restants = cadresRestants(etat).size
        if (restants == 0) return 0
        val depot = etat.dateDepot?.let { runCatching { LocalDate.parse(it) }.getOrNull() }
        if (depot != null) {
            // On garde 2 semaines pour la relecture avant le dépôt.
            val semaines = (ChronoUnit.DAYS.between(aujourdHui, depot) / 7.0 - 2).coerceAtLeast(1.0)
            return ceil(restants / semaines).toInt().coerceIn(1, 4)
        }
        val il3Semaines = debutMs(lundi(aujourdHui).minusWeeks(3))
        val recents = etat.cadres.values.count { (it.redigeLe ?: 0) >= il3Semaines }
        return (recents / 3.0).roundToInt().coerceIn(1, 3)
    }

    fun semainesRestantes(etat: Etat, aujourdHui: LocalDate): Long? =
        etat.dateDepot?.let { runCatching { LocalDate.parse(it) }.getOrNull() }
            ?.let { ChronoUnit.WEEKS.between(aujourdHui, it) }

    private val bonusIdees = listOf(
        "Envoyer un extrait à ton accompagnateur",
        "Relire une compétence du référentiel",
        "Rassembler 2 pièces justificatives",
        "Lire un exemple à voix haute",
    )

    /** Objectifs proposés pour une semaine. */
    fun suggerer(etat: Etat, lundi: LocalDate): List<Objectif> {
        val rythme = rythmeConseille(etat, lundi)
        val restants = cadresRestants(etat)
        val liste = mutableListOf<Objectif>()
        liste += Objectif("seances", TypeObjectif.SEANCES, cible = (2 + rythme).coerceAtMost(5))
        restants.take(rythme).forEach { liste += Objectif("rediger-${it.id}", TypeObjectif.REDIGER, cadreId = it.id) }
        liste += Objectif("notes", TypeObjectif.NOTES, cible = 2)
        val aRelire = cadresRediges(etat).maxByOrNull { etatCadre(etat, it.id).redigeLe ?: 0 }
        if (aRelire != null) liste += Objectif("relire-${aRelire.id}", TypeObjectif.RELIRE, cadreId = aRelire.id)
        val idee = bonusIdees[(lundi.toEpochDay() / 7 % bonusIdees.size).toInt()]
        liste += Objectif("bonus", TypeObjectif.LIBRE, texte = idee, bonus = true)
        return liste
    }

    /** Crée la semaine en cours si besoin, et fige le bilan des semaines passées. */
    fun preparerSemaine(etat: Etat, aujourdHui: LocalDate): Etat {
        val debut = lundi(aujourdHui).toString()
        val semaines = etat.semaines.map { s ->
            if (s.bilan == null && s.debut < debut) {
                val faits = s.objectifs.filter { !it.bonus }.count { progression(etat, s, it).fait }
                val total = s.objectifs.count { !it.bonus }
                s.copy(bilan = BilanSemaine(validee = total > 0 && faits == total, faits = faits, total = total))
            } else s
        }.toMutableList()
        if (semaines.none { it.debut == debut }) {
            semaines += Semaine(debut, suggerer(etat, lundi(aujourdHui)))
        }
        return etat.copy(semaines = semaines.sortedBy { it.debut }.takeLast(156))
    }

    data class Progression(val actuel: Int, val cible: Int, val fait: Boolean, val detail: String)

    fun progression(etat: Etat, semaine: Semaine, o: Objectif): Progression {
        val debut = LocalDate.parse(semaine.debut)
        val du = debutMs(debut)
        val au = debutMs(debut.plusWeeks(1))
        return when (o.type) {
            TypeObjectif.SEANCES -> {
                val n = etat.seances.count { it.debut in du until au && it.minutes >= 20 }
                Progression(n.coerceAtMost(o.cible), o.cible, n >= o.cible, "$n/${o.cible}")
            }
            TypeObjectif.REDIGER -> {
                val e = etatCadre(etat, o.cadreId ?: "")
                val fait = estRedige(e) || o.faitManuel
                Progression(e.caracteres, MAX_CARACTERES, fait, "${e.caracteres}/$MAX_CARACTERES")
            }
            TypeObjectif.CARACTERES -> {
                val n = gainEntre(etat, du, au)
                Progression(n.coerceAtMost(o.cible), o.cible, n >= o.cible, "$n/${o.cible}")
            }
            TypeObjectif.NOTES -> {
                val n = etat.notes.count { it.date in du until au }
                Progression(n.coerceAtMost(o.cible), o.cible, n >= o.cible, "$n/${o.cible}")
            }
            TypeObjectif.RELIRE, TypeObjectif.LIBRE ->
                Progression(if (o.faitManuel) 1 else 0, 1, o.faitManuel, if (o.faitManuel) "fait" else "à faire")
        }
    }

    fun gainEntre(etat: Etat, du: Long, au: Long): Int {
        val avant = etat.lectures.lastOrNull { it.date < du }?.total
            ?: etat.lectures.firstOrNull { it.date in du until au }?.total ?: return 0
        val fin = etat.lectures.lastOrNull { it.date < au }?.total ?: return 0
        return (fin - avant).coerceAtLeast(0)
    }

    fun libelle(o: Objectif): String = when (o.type) {
        TypeObjectif.SEANCES -> "${o.cible} séances d'écriture de 25 min"
        TypeObjectif.REDIGER -> "Rédiger ${Referentiel.cadre(o.cadreId ?: "")?.libelle ?: "un exemple"}"
        TypeObjectif.CARACTERES -> "Écrire ${o.cible} caractères"
        TypeObjectif.NOTES -> if (o.cible == 1) "Noter 1 idée de situation vécue" else "Noter ${o.cible} idées de situations vécues"
        TypeObjectif.RELIRE -> "Relire ${Referentiel.cadre(o.cadreId ?: "")?.libelle ?: "un exemple"}"
        TypeObjectif.LIBRE -> (if (o.bonus) "Défi bonus : " else "") + (o.texte ?: "")
    }

    fun xpObjectif(o: Objectif): Int = when {
        o.bonus -> 50
        o.type == TypeObjectif.REDIGER -> 40
        else -> 20
    }

    fun estValidee(etat: Etat, s: Semaine): Boolean {
        s.bilan?.let { return it.validee }
        val obligatoires = s.objectifs.filter { !it.bonus }
        return obligatoires.isNotEmpty() && obligatoires.all { progression(etat, s, it).fait }
    }

    // ---------- Séries et jokers ----------

    /** Série de semaines validées (un joker compte comme validée), jusqu'à la semaine en cours. */
    fun serie(etat: Etat, aujourdHui: LocalDate): Int {
        val parDebut = etat.semaines.associateBy { it.debut }
        var lundi = lundi(aujourdHui)
        var n = 0
        val courante = parDebut[lundi.toString()]
        if (courante != null && (estValidee(etat, courante) || courante.joker)) n++
        lundi = lundi.minusWeeks(1)
        while (true) {
            val s = parDebut[lundi.toString()] ?: break
            if (!(estValidee(etat, s) || s.joker)) break
            n++
            lundi = lundi.minusWeeks(1)
        }
        return n
    }

    fun meilleureSerie(etat: Etat): Int {
        var meilleure = 0
        var courante = 0
        var precedent: LocalDate? = null
        for (s in etat.semaines.sortedBy { it.debut }) {
            val d = LocalDate.parse(s.debut)
            val ok = estValidee(etat, s) || s.joker
            courante = if (ok && precedent != null && d == precedent.plusWeeks(1)) courante + 1 else if (ok) 1 else 0
            meilleure = maxOf(meilleure, courante)
            precedent = d
        }
        return meilleure
    }

    /** 1 joker au départ, puis 1 de plus toutes les 4 semaines validées ; 2 au maximum en réserve. */
    fun jokersDisponibles(etat: Etat): Int {
        val validees = etat.semaines.count { !it.joker && estValidee(etat, it) }
        val utilises = etat.semaines.count { it.joker }
        return (1 + validees / 4 - utilises).coerceIn(0, 2)
    }

    // ---------- XP et niveaux ----------

    fun xp(etat: Etat): Int {
        var total = 0
        total += etat.seances.sumOf { (it.minutes * 0.8).roundToInt() }
        total += cadresRediges(etat).size * 100
        total += etat.notes.size * 10
        for (s in etat.semaines) {
            if (s.joker) continue
            total += s.objectifs.filter { progression(etat, s, it).fait }.sumOf { xpObjectif(it) }
            if (estValidee(etat, s)) total += 100
        }
        return total
    }

    data class Niveau(val niveau: Int, val xpDansNiveau: Int, val xpPourSuivant: Int)

    fun niveau(xp: Int): Niveau {
        var niveau = 1
        var reste = xp
        while (true) {
            val besoin = 150 + 50 * (niveau - 1)
            if (reste < besoin) return Niveau(niveau, reste, besoin)
            reste -= besoin
            niveau++
        }
    }

    // ---------- Badges ----------

    data class Badge(val id: String, val nom: String, val description: String, val obtenu: Boolean)

    fun badges(etat: Etat): List<Badge> {
        val minutes = etat.seances.sumOf { it.minutes }
        val applicables = cadresApplicables(etat).size
        val rediges = cadresRediges(etat).size
        val parSemaine = etat.seances.groupBy { lundi(jour(it.debut)) }
        val domaineFini = Referentiel.domaines.any { d ->
            val cadres = Referentiel.cadresDuDomaine(d.numero).filter { !etatCadre(etat, it.id).nonConcerne }
            cadres.isNotEmpty() && cadres.all { estRedige(etatCadre(etat, it.id)) }
        }
        return listOf(
            Badge("premier_pas", "Premier pas", "Ta première séance d'écriture", etat.seances.isNotEmpty()),
            Badge("reguliere", "Régulière", "3 séances dans la même semaine", parSemaine.values.any { l -> l.count { it.minutes >= 20 } >= 3 }),
            Badge("projet", "Projet écrit", "Le projet professionnel est rédigé", estRedige(etatCadre(etat, "projet"))),
            Badge("serie3", "3 semaines", "3 semaines validées d'affilée", meilleureSerie(etat) >= 3),
            Badge("serie5", "5 semaines", "5 semaines validées d'affilée", meilleureSerie(etat) >= 5),
            Badge("serie10", "10 semaines", "10 semaines validées d'affilée", meilleureSerie(etat) >= 10),
            Badge("domaine", "Domaine fini", "Tous les exemples d'un domaine", domaineFini),
            Badge("dix_heures", "10 h écrites", "10 heures de séances au total", minutes >= 600),
            Badge("leve_tot", "Lève-tôt", "Une séance avant 8 h", etat.seances.any { Instant.ofEpochMilli(it.debut).atZone(zone).hour < 8 }),
            Badge("mi_parcours", "Mi-parcours", "La moitié des exemples rédigés", applicables > 0 && rediges * 2 >= applicables),
            Badge("complet", "Livret complet", "Tous les exemples rédigés", applicables > 0 && rediges == applicables),
            Badge("depose", "Livret déposé", "Le livret 2 est déposé", "depose" in etat.jalons),
            Badge("diplomee", "Diplômée", "Le diplôme est obtenu", "diplomee" in etat.jalons),
        )
    }

    // ---------- Bilan ----------

    data class Bilan(val debut: LocalDate, val validee: Boolean, val faits: Int, val total: Int, val minutes: Int, val cadres: Int)

    fun bilanSemaineDerniere(etat: Etat, aujourdHui: LocalDate): Bilan? {
        val debut = lundi(aujourdHui).minusWeeks(1)
        val s = etat.semaines.firstOrNull { it.debut == debut.toString() } ?: return null
        val du = debutMs(debut)
        val au = debutMs(debut.plusWeeks(1))
        val obligatoires = s.objectifs.filter { !it.bonus }
        return Bilan(
            debut = debut,
            validee = estValidee(etat, s) || s.joker,
            faits = s.bilan?.faits ?: obligatoires.count { progression(etat, s, it).fait },
            total = s.bilan?.total ?: obligatoires.size,
            minutes = etat.seances.filter { it.debut in du until au }.sumOf { it.minutes },
            cadres = etat.cadres.values.count { (it.redigeLe ?: -1) in du until au },
        )
    }

    /** Le créneau où elle écrit le plus (4 dernières semaines), par ex. « le mardi soir ». */
    fun meilleurMoment(etat: Etat, aujourdHui: LocalDate): String? {
        val depuis = debutMs(aujourdHui.minusWeeks(4))
        val recentes = etat.seances.filter { it.debut >= depuis }
        if (recentes.size < 3) return null
        val (jourSem, moment) = recentes.groupBy {
            val z = Instant.ofEpochMilli(it.debut).atZone(zone)
            z.dayOfWeek to when (z.hour) { in 5..11 -> "matin"; in 12..17 -> "après-midi"; else -> "soir" }
        }.maxBy { e -> e.value.sumOf { it.minutes } }.key
        val jours = listOf("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
        return "le ${jours[jourSem.value - 1]} $moment"
    }
}
