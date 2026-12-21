package fr.capvae

import fr.capvae.data.EtatCadre
import fr.capvae.data.Etat
import fr.capvae.data.Objectif
import fr.capvae.data.Seance
import fr.capvae.data.Semaine
import fr.capvae.data.TypeObjectif
import fr.capvae.logic.Jeu
import fr.capvae.model.Referentiel
import fr.capvae.update.MiseAJour
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.time.LocalDate
import java.time.ZoneId

class JeuTest {
    private val lundi = LocalDate.of(2026, 12, 21)

    @Before
    fun zone() { Jeu.zone = ZoneId.of("Europe/Paris") }

    private fun seance(jour: LocalDate, minutes: Int = 25, heure: Int = 20) =
        Seance(jour.atTime(heure, 0).atZone(Jeu.zone).toInstant().toEpochMilli(), minutes)

    @Test
    fun leLivretCompte23ExemplesPlusLeProjet() {
        assertEquals(24, Referentiel.cadres.size)
        assertEquals(listOf(5, 6, 6, 3, 3), Referentiel.domaines.map { Referentiel.cadresDuDomaine(it.numero).size })
    }

    @Test
    fun lesCompetencesNonExerceesSortentDuCalcul() {
        val ids = Referentiel.cadres.filter { it.competence?.code == "C2" }.map { it.id }
        val etat = Etat(cadres = ids.associateWith { EtatCadre(nonConcerne = true) } + ("projet" to EtatCadre(caracteres = 1200)))
        assertEquals(23, Jeu.cadresApplicables(etat).size)
        assertEquals(1, Jeu.cadresRediges(etat).size)
        assertEquals(4, Jeu.pourcentage(etat))
    }

    @Test
    fun objectifsProposesSelonLaDateDeDepot() {
        // 24 cadres à écrire, dépôt dans 14 semaines dont 2 de relecture : 2 par semaine.
        val etat = Etat(dateDepot = lundi.plusWeeks(14).toString())
        assertEquals(2, Jeu.rythmeConseille(etat, lundi))
        val o = Jeu.suggerer(etat, lundi)
        assertEquals(2, o.count { it.type == TypeObjectif.REDIGER })
        assertEquals("projet", o.first { it.type == TypeObjectif.REDIGER }.cadreId)
        assertEquals(4, o.first { it.type == TypeObjectif.SEANCES }.cible)
        assertTrue(o.single { it.bonus }.type == TypeObjectif.LIBRE)
    }

    @Test
    fun semaineValideeEtSerie() {
        val objectifs = listOf(Objectif("seances", TypeObjectif.SEANCES, 2), Objectif("bonus", TypeObjectif.LIBRE, texte = "x", bonus = true))
        var etat = Etat(
            semaines = listOf(
                Semaine(lundi.minusWeeks(2).toString(), objectifs),
                Semaine(lundi.minusWeeks(1).toString(), objectifs),
                Semaine(lundi.toString(), objectifs),
            ),
            seances = listOf(
                seance(lundi.minusWeeks(2)), seance(lundi.minusWeeks(2).plusDays(2)),
                seance(lundi.minusWeeks(1)), seance(lundi.minusWeeks(1).plusDays(3)),
                seance(lundi),
            ),
        )
        // Semaine en cours pas encore validée : la série compte les 2 précédentes.
        assertEquals(2, Jeu.serie(etat, lundi.plusDays(2)))
        etat = etat.copy(seances = etat.seances + seance(lundi.plusDays(1)))
        assertEquals(3, Jeu.serie(etat, lundi.plusDays(2)))
        assertEquals(3, Jeu.meilleureSerie(etat))
    }

    @Test
    fun unJokerProtegeLaSerie() {
        val objectifs = listOf(Objectif("seances", TypeObjectif.SEANCES, 1))
        val etat = Etat(
            semaines = listOf(
                Semaine(lundi.minusWeeks(2).toString(), objectifs),
                Semaine(lundi.minusWeeks(1).toString(), objectifs, joker = true),
            ),
            seances = listOf(seance(lundi.minusWeeks(2))),
        )
        assertEquals(2, Jeu.serie(etat, lundi))
        assertEquals(0, Jeu.jokersDisponibles(etat))
    }

    @Test
    fun leBilanEstFigeEnFinDeSemaine() {
        val etat = Etat(
            semaines = listOf(Semaine(lundi.minusWeeks(1).toString(), listOf(Objectif("seances", TypeObjectif.SEANCES, 1)))),
            seances = listOf(seance(lundi.minusWeeks(1).plusDays(4))),
        )
        val prepare = Jeu.preparerSemaine(etat, lundi)
        assertEquals(2, prepare.semaines.size)
        assertTrue(prepare.semaines.first().bilan!!.validee)
        assertNull(prepare.semaines.last().bilan)
    }

    @Test
    fun niveauxEtXp() {
        assertEquals(1, Jeu.niveau(0).niveau)
        assertEquals(2, Jeu.niveau(150).niveau)
        assertEquals(3, Jeu.niveau(350).niveau)
        assertEquals(20, Jeu.xp(Etat(seances = listOf(seance(lundi)))))
    }

    @Test
    fun badgeLeveTot() {
        val etat = Etat(seances = listOf(seance(lundi, heure = 7)))
        assertTrue(Jeu.badges(etat).first { it.id == "leve_tot" }.obtenu)
        assertFalse(Jeu.badges(Etat()).any { it.obtenu })
    }

    @Test
    fun choixDeLaMiseAJour() {
        val json = """[
          {"tag_name":"v0.12.0","draft":false,"prerelease":false,"assets":[]},
          {"tag_name":"cap-vae-v0.3.0","draft":true,"prerelease":false,"assets":[{"name":"cap-vae.apk","browser_download_url":"https://x/draft.apk"}]},
          {"tag_name":"cap-vae-v0.10.0","draft":false,"prerelease":false,"body":"notes","assets":[{"name":"cap-vae-0.10.0.apk","browser_download_url":"https://x/10.apk"}]},
          {"tag_name":"cap-vae-v0.9.1","draft":false,"prerelease":false,"assets":[{"name":"cap-vae-0.9.1.apk","browser_download_url":"https://x/9.apk"}]}
        ]"""
        val v = MiseAJour.choisir(json, "cap-vae-v")!!
        assertEquals("0.10.0", v.nom)
        assertEquals("https://x/10.apk", v.apkUrl)
        assertTrue(MiseAJour.comparer("0.10.0", "0.9.9") > 0)
        assertEquals(0, MiseAJour.comparer("1.0", "1.0.0"))
    }
}
