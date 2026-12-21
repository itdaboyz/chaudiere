package fr.capvae

import fr.capvae.docx.DocxReader
import fr.capvae.docx.LectureLivret
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.ByteArrayOutputStream
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

class DocxReaderTest {

    private fun p(texte: String) = "<w:p><w:r><w:t xml:space=\"preserve\">$texte</w:t></w:r></w:p>"
    private fun cellule(vararg paragraphes: String) = "<w:tc>${paragraphes.joinToString("")}</w:tc>"
    private fun ligne(vararg cellules: String) = "<w:tr>${cellules.joinToString("")}</w:tr>"

    private fun docx(corps: String): ByteArray {
        val xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
            <w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>$corps</w:body></w:document>"""
        val out = ByteArrayOutputStream()
        ZipOutputStream(out).use { z ->
            z.putNextEntry(ZipEntry("[Content_Types].xml")); z.write("<Types/>".toByteArray()); z.closeEntry()
            z.putNextEntry(ZipEntry("word/document.xml")); z.write(xml.toByteArray()); z.closeEntry()
        }
        return out.toByteArray()
    }

    /** Reproduit la structure du modèle officiel : projet, puis tableaux par compétence. */
    private val livret = docx(
        p("Votre projet") +
            p("Synthétiser (maximum 1500 caractères) votre projet professionnel et précisez les raisons") +
            p("Je travaille en PUI depuis six ans.") + p("Je veux faire reconnaître mon expérience.") +
            p("Vos expériences professionnelles") +
            "<w:tbl>" +
            ligne(cellule(p("Domaine 1")), cellule(p("Délivrer des produits de santé"))) +
            ligne(
                cellule(p("1. Délivrance des produits de santé"), p("• Evaluation de la conformité des ordonnances")),
                cellule(p("C1 - Délivrer des produits de santé après analyse des ordonnances")),
                cellule(p("Avez-vous réalisé la délivrance de produits de santé ?"), p("❑ Oui"), p("❑ Non")),
            ) +
            ligne(cellule(p("Exemple 1 (maximum 1500 caractères)"))) +
            ligne(cellule(p("Un matin, une prescription d'héparine m'a alertée."), p("J'ai vérifié le poids du patient."))) +
            ligne(cellule(p("Domaine 1")), cellule(p("Délivrer des produits de santé"))) +
            ligne(cellule(p("Exemple 2 (maximum 1500 caractères)"))) +
            ligne(cellule(p(""))) +
            ligne(cellule(p("C11 - Accompagner les pairs, les personnes en formation"))) +
            ligne(cellule(p("Exemple (maximum 1500 caractères)"))) +
            ligne(cellule(p("J'ai accueilli une stagiaire pendant trois semaines."))) +
            "</w:tbl>" +
            p("Récapitulatif de vos pièces justificatives") +
            p("Texte qui ne doit être compté nulle part")
    )

    @Test
    fun retrouveLesCadresEtLeurTexte() {
        val l = DocxReader.lire(livret.inputStream())
        assertEquals("Je travaille en PUI depuis six ans.\nJe veux faire reconnaître mon expérience.", l.textes["projet"])
        assertEquals("Un matin, une prescription d'héparine m'a alertée.\nJ'ai vérifié le poids du patient.", l.textes["C1-1"])
        assertEquals("", l.textes["C1-2"])
        assertEquals("J'ai accueilli une stagiaire pendant trois semaines.", l.textes["C11-1"])
        assertEquals(4, l.cadresReperes)
        assertFalse(l.textes.values.any { it.contains("nulle part") || it.contains("Domaine") })
    }

    @Test
    fun compteLesCaracteresCommeWord() {
        assertEquals(13, LectureLivret.compter("Bonjour\ntous !"))
        val l = DocxReader.lire(livret.inputStream())
        assertEquals("J'ai accueilli une stagiaire pendant trois semaines.".length, l.caracteres["C11-1"])
    }

    @Test
    fun refuseUnFichierQuiNEstPasUnWord() {
        val r = runCatching { DocxReader.lire("pas un zip".byteInputStream()) }
        assertTrue(r.isFailure)
    }
}
