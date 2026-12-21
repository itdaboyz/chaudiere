package fr.capvae.data

import android.content.Context
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.serialization.json.Json
import java.io.File

/** Toutes les données restent dans un fichier JSON sur le téléphone. */
class Store private constructor(private val fichier: File) {
    private val json = Json { ignoreUnknownKeys = true; encodeDefaults = false }
    private val _etat = MutableStateFlow(charger())
    val etat: StateFlow<Etat> = _etat

    private fun charger(): Etat = try {
        if (fichier.exists()) json.decodeFromString(Etat.serializer(), fichier.readText()) else Etat()
    } catch (e: Exception) {
        // Fichier abîmé : on le garde de côté plutôt que de l'écraser.
        fichier.copyTo(File(fichier.parentFile, "etat-abime-${System.currentTimeMillis()}.json"), overwrite = true)
        Etat()
    }

    @Synchronized
    fun maj(f: (Etat) -> Etat) {
        val nouveau = f(_etat.value)
        if (nouveau == _etat.value) return
        _etat.value = nouveau
        val tmp = File(fichier.parentFile, fichier.name + ".tmp")
        tmp.writeText(json.encodeToString(Etat.serializer(), nouveau))
        tmp.renameTo(fichier)
    }

    companion object {
        @Volatile private var instance: Store? = null
        fun get(context: Context): Store = instance ?: synchronized(this) {
            instance ?: Store(File(context.applicationContext.filesDir, "etat.json")).also { instance = it }
        }
    }
}
