package fr.capvae.model

/**
 * Structure du dossier de validation (livret 2) du DE de préparateur en pharmacie
 * hospitalière, arrêté du 31 juillet 2024 : un projet, puis 5 domaines et
 * 13 compétences, chacune avec 1 à 3 cadres « Exemple » de 1 500 caractères maximum.
 */
const val MAX_CARACTERES = 1500

/** Seuil à partir duquel un cadre compte comme rédigé (sauf marquage manuel). */
const val SEUIL_REDIGE = 900

data class Domaine(val numero: Int, val titre: String, val court: String)

data class Competence(
    val code: String,
    val domaine: Int,
    val titre: String,
    val nbExemples: Int,
    val questions: List<String>,
)

/** Un cadre à remplir dans le livret : le projet ou un exemple d'une compétence. */
data class Cadre(val id: String, val competence: Competence?, val numero: Int) {
    val libelle: String
        get() = when {
            competence == null -> "Projet professionnel"
            competence.nbExemples == 1 -> "${competence.code}, exemple"
            else -> "${competence.code}, exemple $numero"
        }
}

object Referentiel {
    val domaines = listOf(
        Domaine(1, "Délivrer des produits de santé après analyse des ordonnances", "Délivrance"),
        Domaine(2, "Réaliser des préparations dans un cadre hospitalier", "Préparations"),
        Domaine(3, "Mettre à disposition des dispositifs médicaux stériles et implantables", "Dispositifs médicaux stériles"),
        Domaine(4, "Travailler au sein d'une équipe pluriprofessionnelle", "Travail en équipe"),
        Domaine(5, "Recherche, développement des compétences et amélioration continue", "Recherche et qualité"),
    )

    val competences = listOf(
        Competence(
            "C1", 1, "Délivrer des produits de santé après analyse des ordonnances", 2,
            listOf(
                "Raconte une ordonnance que tu as analysée avant une délivrance. À quoi as-tu été vigilante ?",
                "Décris une fois où tu as détecté un problème sur une prescription. Qu'as-tu vérifié, et qui as-tu prévenu ?",
                "Pour quelles catégories de médicaments as-tu fait de la délivrance ? Choisis-en une et raconte un cas précis.",
            ),
        ),
        Competence(
            "C2", 1, "Réaliser des bilans médicamenteux (conciliation)", 1,
            listOf(
                "Raconte un bilan médicamenteux que tu as fait. Comment as-tu repéré le patient et recueilli les informations ?",
                "Avec quelles sources as-tu croisé les traitements du patient ? Qu'as-tu transmis au pharmacien ?",
            ),
        ),
        Competence(
            "C3", 1, "Conduire des entretiens ciblés (prévention, information, éducation)", 2,
            listOf(
                "Raconte un entretien avec un patient : quel était l'objectif et comment l'as-tu adapté à la personne ?",
                "Décris une information sur le bon usage d'un traitement que tu as donnée. Comment as-tu vérifié qu'elle était comprise ?",
            ),
        ),
        Competence(
            "C4", 2, "Réaliser des préparations (dont stériles et radiopharmaceutiques)", 3,
            listOf(
                "Raconte une préparation que tu as réalisée, de la fiche de fabrication jusqu'à la libération.",
                "Décris les précautions d'hygiène et de sécurité que tu prends en zone à atmosphère contrôlée.",
                "Raconte une préparation où quelque chose ne s'est pas passé comme prévu. Comment as-tu réagi ?",
            ),
        ),
        Competence(
            "C5", 2, "Réaliser des analyses de contrôle qualité", 3,
            listOf(
                "Quels contrôles as-tu réalisés sur une matière première ou une préparation ? Raconte un cas précis.",
                "Décris un résultat de contrôle non conforme. Qu'as-tu fait ensuite ?",
            ),
        ),
        Competence(
            "C6", 3, "Mettre à disposition les dispositifs médicaux stériles et implantables", 2,
            listOf(
                "Raconte comment tu as assuré la traçabilité d'un dispositif médical implantable.",
                "Décris une demande d'un service pour un dispositif médical : comment l'as-tu traitée ?",
            ),
        ),
        Competence(
            "C7", 3, "Mettre en œuvre le processus de stérilisation", 2,
            listOf(
                "Raconte une opération de stérilisation que tu as menée. Quels contrôles as-tu faits ?",
                "Décris comment tu aurais réagi à une non-conformité pendant un cycle de stérilisation.",
            ),
        ),
        Competence(
            "C8", 3, "Contrôler l'environnement et les équipements en stérilisation", 2,
            listOf(
                "Quels contrôles de l'environnement ou des équipements as-tu réalisés pour prévenir le risque infectieux ?",
                "Raconte une qualification ou une maintenance d'équipement à laquelle tu as participé.",
            ),
        ),
        Competence(
            "C9", 4, "Gérer les flux et les stocks", 1,
            listOf(
                "Décris ton activité de gestion des stocks : commandes, réceptions, stocks dans les services.",
                "Raconte une rupture de stock ou un rappel de lot que tu as eu à gérer.",
            ),
        ),
        Competence(
            "C10", 4, "Transmettre des informations au sein d'une équipe pluriprofessionnelle", 1,
            listOf(
                "Avec quels professionnels es-tu en relation ? Raconte une transmission importante que tu as faite.",
                "Décris comment tu organises ton activité pour assurer la continuité du service.",
            ),
        ),
        Competence(
            "C11", 4, "Accompagner les pairs et les personnes en formation", 1,
            listOf(
                "Raconte l'accueil ou la formation d'un stagiaire ou d'un nouveau collègue. Comment t'y es-tu prise ?",
            ),
        ),
        Competence(
            "C12", 5, "Analyser des données scientifiques et professionnelles", 2,
            listOf(
                "Raconte un travail ou une démarche d'amélioration des pratiques auquel tu as participé.",
                "Comment fais-tu pour actualiser tes connaissances ? Donne un exemple concret.",
            ),
        ),
        Competence(
            "C13", 5, "Mettre en œuvre l'amélioration continue de la qualité", 1,
            listOf(
                "Raconte une déclaration d'événement indésirable ou une action qualité à laquelle tu as participé.",
                "Décris un risque professionnel que tu as identifié et ce qui a été mis en place.",
            ),
        ),
    )

    val projet = Cadre("projet", null, 1)

    /** Tous les cadres, dans l'ordre du livret. */
    val cadres: List<Cadre> = listOf(projet) + competences.flatMap { c ->
        (1..c.nbExemples).map { Cadre("${c.code}-$it", c, it) }
    }

    /** Les items de structure conseillés par le livret pour chaque exemple. */
    val planConseille = listOf(
        "Objectifs", "Ressources et méthodes", "Tâches réalisées", "Contraintes",
        "Résultats", "Problèmes rencontrés",
    )

    fun cadre(id: String): Cadre? = cadres.firstOrNull { it.id == id }
    fun competence(code: String): Competence? = competences.firstOrNull { it.code == code }
    fun cadresDuDomaine(numero: Int): List<Cadre> = cadres.filter { it.competence?.domaine == numero }
}
