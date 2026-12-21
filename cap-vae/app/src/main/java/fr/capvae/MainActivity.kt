package fr.capvae

import android.Manifest
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import fr.capvae.notif.Rappels
import fr.capvae.ui.App
import fr.capvae.ui.CapTheme

class MainActivity : ComponentActivity() {
    private val vm: AppViewModel by viewModels()

    private val permissionNotif = registerForActivityResult(ActivityResultContracts.RequestPermission()) {}

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        Rappels.creerCanaux(this)
        Rappels.planifier(this)
        if (Build.VERSION.SDK_INT >= 33) permissionNotif.launch(Manifest.permission.POST_NOTIFICATIONS)
        recevoir(intent)
        setContent { CapTheme { App(vm) } }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        recevoir(intent)
    }

    override fun onResume() {
        super.onResume()
        vm.auDemarrage()
    }

    /** Fichier Word reçu par « Partager » ou « Ouvrir avec ». */
    private fun recevoir(intent: Intent?) {
        val uri: Uri? = when (intent?.action) {
            Intent.ACTION_SEND -> if (Build.VERSION.SDK_INT >= 33)
                intent.getParcelableExtra(Intent.EXTRA_STREAM, Uri::class.java)
            else @Suppress("DEPRECATION") intent.getParcelableExtra(Intent.EXTRA_STREAM)
            Intent.ACTION_VIEW -> intent.data
            else -> null
        }
        if (uri != null) {
            vm.choisirDocument(uri, persistant = false)
            intent?.action = null
        }
    }
}
