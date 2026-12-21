package fr.capvae.docx

import fr.capvae.model.Referentiel
import org.xml.sax.Attributes
import org.xml.sax.helpers.DefaultHandler
import java.io.InputStream
import java.util.zip.ZipInputStream
import javax.xml.parsers.SAXParserFactory

/** Résultat de la lecture du livret Word. */
data class LectureLivret(
    /** Texte de chaque cadre repéré (id du cadre -> texte). */
    val textes: Map<String, String>,
) {
    val caracteres: Map<String, Int> get() = textes.mapValues { compter(it.value) }
    val cadresReperes: Int get() = textes.size

    companion object {
        /** Compte comme Word « caractères (espaces compris) », sans les retours à la ligne. */
        fun compter(texte: String): Int = texte.count { it != '\n' && it != '\r' }
    }
}

/**
 * Lit le modèle Word officiel du livret 2 rempli par la candidate et retrouve le texte
 * de chaque cadre « Exemple » (et du projet) en se repérant aux libellés du modèle.
 * Tout se fait localement : rien n'est envoyé nulle part.
 */
object DocxReader {

    fun lire(input: InputStream): LectureLivret {
        val paragraphes = paragraphes(input)
        return analyser(paragraphes)
    }

    /** Extrait les paragraphes de word/document.xml, dans l'ordre (tableaux compris). */
    fun paragraphes(input: InputStream): List<String> {
        ZipInputStream(input).use { zip ->
            while (true) {
                val entry = zip.nextEntry ?: break
                if (entry.name == "word/document.xml") {
                    val handler = ParagraphHandler()
                    val factory = SAXParserFactory.newInstance().apply { isNamespaceAware = true }
                    factory.newSAXParser().parse(NonClosing(zip), handler)
                    return handler.paragraphes
                }
            }
        }
        throw IllegalArgumentException("Ce fichier n'est pas un document Word (.docx).")
    }

    private val reProjet = Regex("""(?i)synth[ée]tiser.*maximum\s*1\s?500\s*caract""")
    private val reCompetence = Regex("""^C(\d{1,2})\s*[-–]\s""")
    private val reExemple = Regex("""(?i)^exemple\s*(\d*)\s*\(?\s*maximum\s*1\s?500""")
    private val reFin = listOf(
        Regex("""^Domaine\s+\d"""),
        Regex("""^Avez-vous"""),
        Regex("""^(Activités|Compétences)\b"""),
        Regex("""^Annexe\s"""),
        Regex("""^Vos expériences"""),
        Regex("""^Votre parcours"""),
        Regex("""^Si (oui|la réponse)"""),
        Regex("""^Description de vos"""),
        Regex("""^Récapitulatif"""),
        Regex("""^Dossier de validation"""),
        Regex("""^Page \d+ sur"""),
        Regex("""^DGOS"""),
        Regex("""^[•❑]"""),
    )

    fun analyser(paragraphes: List<String>): LectureLivret {
        val textes = linkedMapOf<String, StringBuilder>()
        var competence: String? = null
        val compteurExemples = mutableMapOf<String, Int>()
        var cadreCourant: String? = null

        for (brut in paragraphes) {
            val p = brut.trim()
            if (p.isEmpty()) continue

            if (reProjet.containsMatchIn(p)) {
                cadreCourant = "projet"
                textes.getOrPut("projet") { StringBuilder() }
                continue
            }
            val mc = reCompetence.find(p)
            if (mc != null) {
                competence = "C${mc.groupValues[1].toInt()}"
                cadreCourant = null
                continue
            }

            val ex = reExemple.find(p)
            if (ex != null) {
                val comp = competence
                if (comp != null && Referentiel.competence(comp) != null) {
                    val n = ex.groupValues[1].toIntOrNull()
                        ?: (compteurExemples.getOrDefault(comp, 0) + 1)
                    compteurExemples[comp] = n
                    val id = "$comp-$n"
                    if (Referentiel.cadre(id) != null) {
                        cadreCourant = id
                        textes.getOrPut(id) { StringBuilder() }
                    } else {
                        cadreCourant = null
                    }
                }
                continue
            }
            if (reFin.any { it.containsMatchIn(p) }) {
                cadreCourant = null
                continue
            }
            val id = cadreCourant ?: continue
            val sb = textes.getValue(id)
            if (sb.isNotEmpty()) sb.append('\n')
            sb.append(p)
        }
        return LectureLivret(textes.mapValues { it.value.toString() })
    }

    private class ParagraphHandler : DefaultHandler() {
        val paragraphes = mutableListOf<String>()
        private var courant: StringBuilder? = null
        private var dansTexte = false

        override fun startElement(uri: String?, localName: String, qName: String?, attributes: Attributes?) {
            when (localName) {
                "p" -> courant = StringBuilder()
                "t" -> dansTexte = true
                "tab" -> courant?.append(' ')
                "br", "cr" -> courant?.append(' ')
            }
        }

        override fun endElement(uri: String?, localName: String, qName: String?) {
            when (localName) {
                "p" -> {
                    courant?.let { paragraphes.add(it.toString()) }
                    courant = null
                }
                "t" -> dansTexte = false
            }
        }

        override fun characters(ch: CharArray, start: Int, length: Int) {
            if (dansTexte) courant?.append(ch, start, length)
        }
    }

    /** Empêche le parseur XML de fermer le flux zip. */
    private class NonClosing(private val inner: InputStream) : InputStream() {
        override fun read(): Int = inner.read()
        override fun read(b: ByteArray, off: Int, len: Int): Int = inner.read(b, off, len)
        override fun close() {}
    }
}
