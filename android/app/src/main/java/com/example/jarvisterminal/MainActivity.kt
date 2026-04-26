package com.example.jarvisterminal

import android.Manifest
import android.content.pm.PackageManager
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import okhttp3.*
import okio.ByteString

class MainActivity : ComponentActivity(), TextToSpeech.OnInitListener {
    
    private var tts: TextToSpeech? = null
    private var webSocket: WebSocket? = null
    private val client = OkHttpClient.Builder()
        .pingInterval(15, java.util.concurrent.TimeUnit.SECONDS)
        .build()
    
    private var audioRecord: AudioRecord? = null
    private var isStreaming = false
    private var currentIpAddress = "10.58.182.190"
    
    // Auto-reconnect throttle flag
    private var isConnecting = false

    // UI States
    private val jarvisResponse = mutableStateOf("Standby.")
    private val isServerConnected = mutableStateOf(false)
    private val isArcReactorActive = mutableStateOf(false)

    private val requestPermissionLauncher = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { isGranted: Boolean ->
        if (isGranted) {
            setupAudio()
        } else {
            jarvisResponse.value = "Microphone permission required."
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        tts = TextToSpeech(this, this)
        
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            requestPermissionLauncher.launch(Manifest.permission.RECORD_AUDIO)
        } else {
            setupAudio()
        }
        
        setContent {
            JarvisTheme {
                JarvisScreen()
            }
        }
    }
    
    override fun onInit(status: Int) {
        if (status == TextToSpeech.SUCCESS) {
            tts?.language = java.util.Locale.US
            
            // Set up Android native hooks so the Mac knows when Jarvis finishes speaking
            tts?.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
                override fun onStart(utteranceId: String?) {}
                override fun onDone(utteranceId: String?) {
                    // Tell the Python server we are listening again natively
                    webSocket?.send("TTS_DONE")
                }
                override fun onError(utteranceId: String?) {
                    webSocket?.send("TTS_DONE")
                }
            })
        }
    }
    
    private fun connectToServer(ip: String) {
        if (isServerConnected.value || isConnecting) return
        
        isConnecting = true
        currentIpAddress = ip
        jarvisResponse.value = "Establishing uplink to $ip..."
        
        val request = Request.Builder().url("ws://$ip:8000/stt").build()
        webSocket = client.newWebSocket(request, object : WebSocketListener() {
            override fun onOpen(webSocket: WebSocket, response: Response) {
                isServerConnected.value = true
                isConnecting = false
                jarvisResponse.value = "Uplink Secure. Streaming..."
                
                runOnUiThread {
                    tts?.speak("Live stream active. Awaiting wake word.", TextToSpeech.QUEUE_FLUSH, null, "BOOT_TTS")
                }
                
                startMicrophoneStream()
            }
            
            override fun onMessage(webSocket: WebSocket, text: String) {
                // If Mac Server intercepted a Wake Word mid-speech
                if (text == "STOP_TTS") {
                    runOnUiThread {
                        tts?.stop()
                        jarvisResponse.value = "Interrupted. Listening..."
                    }
                    return
                }
                
                jarvisResponse.value = text
                runOnUiThread {
                    // Send TTS with a valid ID so the `onDone` callback fires
                    tts?.speak(text, TextToSpeech.QUEUE_FLUSH, null, "JARVIS_RESPONSE_${System.currentTimeMillis()}")
                }
            }
            
            override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
                handleDisconnect("Connection Terminated")
            }
            
            override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
                handleDisconnect("Connection Failed: ${t.message}")
            }
        })
    }
    
    private fun handleDisconnect(reason: String) {
        isServerConnected.value = false
        isConnecting = false
        jarvisResponse.value = reason
        stopMicrophoneStream()
        
        if (isArcReactorActive.value) {
            jarvisResponse.value = "Connection lost. Retrying in 3s..."
            Handler(Looper.getMainLooper()).postDelayed({
                if (isArcReactorActive.value && !isServerConnected.value) {
                    connectToServer(currentIpAddress)
                }
            }, 3000)
        }
    }
    
    private fun setupAudio() {
        val sampleRate = 16000
        val channelConfig = AudioFormat.CHANNEL_IN_MONO
        val audioFormat = AudioFormat.ENCODING_PCM_16BIT
        val minBufSize = AudioRecord.getMinBufferSize(sampleRate, channelConfig, audioFormat)
        
        try {
            audioRecord = AudioRecord(
                MediaRecorder.AudioSource.MIC,
                sampleRate,
                channelConfig,
                audioFormat,
                minBufSize
            )
        } catch (e: Exception) {
            e.printStackTrace()
        }
    }
    
    private fun startMicrophoneStream() {
        if (isStreaming || audioRecord?.state != AudioRecord.STATE_INITIALIZED) return
        
        audioRecord?.startRecording()
        isStreaming = true
        
        val bufferSize = 1024
        val audioData = ByteArray(bufferSize)
        
        CoroutineScope(Dispatchers.IO).launch {
            try {
                while (isStreaming && isServerConnected.value) {
                    val readSize = audioRecord?.read(audioData, 0, bufferSize) ?: 0
                    if (readSize > 0) {
                        val validData = audioData.copyOf(readSize)
                        webSocket?.send(ByteString.of(*validData))
                    }
                }
            } catch (e: Exception) {
                e.printStackTrace()
                isStreaming = false
            }
        }
    }
    
    private fun stopMicrophoneStream() {
        if (!isStreaming) return
        isStreaming = false
        audioRecord?.stop()
    }
    
    private fun toggleArcReactor(ip: String) {
        isArcReactorActive.value = !isArcReactorActive.value
        if (isArcReactorActive.value) {
            connectToServer(ip)
        } else {
            isConnecting = false
            webSocket?.close(1000, "Manually Disconnected by User")
            webSocket = null
            stopMicrophoneStream()
            jarvisResponse.value = "Terminal Offline."
        }
    }
    
    override fun onDestroy() {
        super.onDestroy()
        tts?.shutdown()
        stopMicrophoneStream()
        audioRecord?.release()
        webSocket?.close(1000, "App Destroyed")
    }

    @Composable
    fun JarvisTheme(content: @Composable () -> Unit) {
        MaterialTheme(
            colorScheme = darkColorScheme(
                background = Color(0xFF0D0D10),
                surface = Color(0xFF151515),
                primary = Color(0xFF00FFCC)
            ),
            content = content
        )
    }

    @Composable
    fun JarvisScreen() {
        var ipAddress by remember { mutableStateOf(currentIpAddress) }
        
        Column(
            modifier = Modifier
                .fillMaxSize()
                .background(MaterialTheme.colorScheme.background)
                .padding(24.dp),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Text(
                text = "JARVIS TERMINAL",
                color = MaterialTheme.colorScheme.primary,
                fontSize = 26.sp,
                fontWeight = FontWeight.Black,
                letterSpacing = 2.sp,
                modifier = Modifier.padding(top = 50.dp)
            )
            
            Spacer(modifier = Modifier.height(30.dp))
            
            OutlinedTextField(
                value = ipAddress,
                onValueChange = { ipAddress = it },
                label = { Text("Server IP", color = Color.Gray) },
                colors = OutlinedTextFieldDefaults.colors(
                    focusedBorderColor = MaterialTheme.colorScheme.primary,
                    unfocusedBorderColor = Color.DarkGray,
                    focusedTextColor = Color.White,
                    unfocusedTextColor = Color.LightGray
                ),
                modifier = Modifier.fillMaxWidth()
            )
            
            Spacer(modifier = Modifier.weight(1f))
            
            val animatedColor by animateColorAsState(
                targetValue = if (isServerConnected.value) Color(0xFF00FFAA) 
                              else if (isArcReactorActive.value) Color(0xFFAAAA00) 
                              else Color(0xFF333333),
                animationSpec = tween(500)
            )
            
            val shadowSize = if (isServerConnected.value) 50.dp else 0.dp
            
            Box(
                contentAlignment = Alignment.Center,
                modifier = Modifier
                    .size(220.dp)
                    .shadow(shadowSize, CircleShape, spotColor = animatedColor)
                    .clip(CircleShape)
                    .background(animatedColor.copy(alpha = 0.8f))
                    .clickable { toggleArcReactor(ipAddress) }
            ) {
                Text(
                    text = if (isServerConnected.value) "ONLINE" 
                           else if (isArcReactorActive.value) "CONNECTING" 
                           else "TAP TO SYNC",
                    color = if (isServerConnected.value) Color.Black else Color.White,
                    fontWeight = FontWeight.Black,
                    fontSize = 18.sp
                )
            }
            
            Spacer(modifier = Modifier.weight(1f))
            
            Text(
                text = jarvisResponse.value,
                color = Color.White,
                fontSize = 18.sp,
                fontWeight = FontWeight.Medium,
                modifier = Modifier.padding(bottom = 50.dp),
                textAlign = androidx.compose.ui.text.style.TextAlign.Center
            )
        }
    }
}