package fr.capvae.data

import kotlinx.serialization.Serializable

@Serializable
data class EtatCadre(
    val caracteres: Int = 0,
    /** Marqué rédigé à la main (si la lecture du Word ne suffit pas). */
    val redigeManuel: Boolean = false,
    /** Compétence non exercée : la candidate coche « Non » dans le livret. */
    val nonConcerne: Boolean = false,
    /** Date (ms) à laquelle le cadre est passé « rédigé ». */
    val redigeLe: Long? = null,
)

@Serializable
data class Seance(
    val debut: Long,
    val minutes: Int,
    val cadreId: String? = null,
    val ressenti: String? = null,
    val gainCaracteres: Int = 0,
)

@Serializable
data class Note(val id: Long, val date: Long, val competence: String? = null, val texte: String)

@Serializable
enum class TypeObjectif { SEANCES, REDIGER, CARACTERES, NOTES, RELIRE, LIBRE }

@Serializable
data class Objectif(
    val id: String,
    val type: TypeObjectif,
    val cible: Int = 1,
    val cadreId: String? = null,
    val texte: String? = null,
    val faitManuel: Boolean = false,
    val bonus: Boolean = false,
)

@Serializable
data class BilanSemaine(val validee: Boolean, val faits: Int, val total: Int)

@Serializable
data class Semaine(
    /** Lundi de la semaine, au format AAAA-MM-JJ. */
    val debut: String,
    val objectifs: List<Objectif>,
    val joker: Boolean = false,
    /** Figé quand la semaine est terminée. */
    val bilan: BilanSemaine? = null,
)

@Serializable
data class SeanceEnCours(
    val debut: Long,
    /** null = séance libre, sans durée. */
    val dureeMin: Int?,
    val cadreId: String?,
    val pauseDepuis: Long? = null,
    val pauseCumulMs: Long = 0,
    val question: Int = 0,
)

@Serializable
data class Lecture(val date: Long, val total: Int, val reperes: Int)

@Serializable
data class Etat(
    val prenom: String = "",
    val dateDepot: String? = null,
    val docUri: String? = null,
    val docNom: String? = null,
    val cadres: Map<String, EtatCadre> = emptyMap(),
    val seances: List<Seance> = emptyList(),
    val notes: List<Note> = emptyList(),
    val semaines: List<Semaine> = emptyList(),
    val enCours: SeanceEnCours? = null,
    val lectures: List<Lecture> = emptyList(),
    /** Étapes déclarées à la main : "depose", "diplomee". */
    val jalons: Set<String> = emptySet(),
    val rappelsActifs: Boolean = true,
    val rappelHeure: Int = 19,
    val dernierControleMaj: Long = 0,
    val accueilFait: Boolean = false,
)
