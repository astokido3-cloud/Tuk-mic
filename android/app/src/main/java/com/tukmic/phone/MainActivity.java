package com.tukmic.phone;

import android.Manifest;
import android.app.Activity;
import android.content.Context;
import android.content.pm.PackageManager;
import android.media.AudioFormat;
import android.media.AudioRecord;
import android.media.MediaRecorder;
import android.net.wifi.WifiManager;
import android.os.Bundle;
import android.os.Build;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.ArrayList;
import java.util.concurrent.atomic.AtomicBoolean;

public final class MainActivity extends Activity {
    private static final int AUDIO_PERMISSION = 10;
    private static final int DISCOVERY_PORT = 47831;
    private static final int SAMPLE_RATE = 48000;
    private static final int FRAME_BYTES = 960; // 10 ms of mono PCM16.
    private final AtomicBoolean streaming = new AtomicBoolean(false);
    private volatile DatagramSocket discoverySocket;
    private volatile DatagramSocket audioSocket;
    private volatile AudioRecord recorder;
    private TextView status;
    private Button streamButton;
    private boolean waitingForPermission;

    @Override
    public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        buildUi();
    }

    private void buildUi() {
        int pad = dp(22);
        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(pad, dp(38), pad, pad);
        page.setBackgroundColor(0xFF0B1420);

        TextView brand = text("◉  tuk mic", 27, 0xFF8BE9E0, true);
        page.addView(brand);
        TextView subtitle = text("PHONE MICROPHONE → PC", 11, 0xFF9EACBC, true);
        LinearLayout.LayoutParams subParams = params();
        subParams.topMargin = dp(7);
        page.addView(subtitle, subParams);

        TextView heading = text("Use your phone as the mic", 23, 0xFFF1F7FF, true);
        LinearLayout.LayoutParams headingParams = params();
        headingParams.topMargin = dp(42);
        page.addView(heading, headingParams);
        TextView help = text("Connect your phone and PC to the same Wi-Fi, start Tuk Mic on the PC, then tap the button below. The phone finds the PC automatically.", 14, 0xFFA2B1C2, false);
        help.setLineSpacing(dp(3), 1f);
        LinearLayout.LayoutParams helpParams = params();
        helpParams.topMargin = dp(10);
        page.addView(help, helpParams);

        status = text("Ready to find Tuk Mic on Wi-Fi", 13, 0xFFA2B1C2, false);
        LinearLayout.LayoutParams statusParams = params();
        statusParams.topMargin = dp(27);
        page.addView(status, statusParams);
        streamButton = new Button(this);
        streamButton.setText("Find PC and start mic");
        streamButton.setTextColor(0xFF092023);
        streamButton.setBackgroundTintList(android.content.res.ColorStateList.valueOf(0xFF92EADD));
        LinearLayout.LayoutParams buttonParams = params();
        buttonParams.topMargin = dp(11);
        page.addView(streamButton, buttonParams);
        streamButton.setOnClickListener(view -> toggleStreaming());

        TextView format = text("Live audio · 48 kHz · mono · 16-bit", 11, 0xFF718195, false);
        format.setGravity(android.view.Gravity.CENTER_HORIZONTAL);
        LinearLayout.LayoutParams formatParams = params();
        formatParams.topMargin = dp(18);
        page.addView(format, formatParams);
        setContentView(page);
    }

    private TextView text(String value, int size, int color, boolean bold) {
        TextView view = new TextView(this);
        view.setText(value);
        view.setTextSize(size);
        view.setTextColor(color);
        if (bold) view.setTypeface(null, android.graphics.Typeface.BOLD);
        return view;
    }

    private LinearLayout.LayoutParams params() {
        return new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    private void toggleStreaming() {
        if (streaming.get()) {
            stopStreaming();
            return;
        }
        ArrayList<String> missing = new ArrayList<>();
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            missing.add(Manifest.permission.RECORD_AUDIO);
        }
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.NEARBY_WIFI_DEVICES) != PackageManager.PERMISSION_GRANTED) {
            missing.add(Manifest.permission.NEARBY_WIFI_DEVICES);
        }
        if (!missing.isEmpty()) {
            waitingForPermission = true;
            requestPermissions(missing.toArray(new String[0]), AUDIO_PERMISSION);
            return;
        }
        findAndStream();
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] results) {
        super.onRequestPermissionsResult(requestCode, permissions, results);
        if (requestCode == AUDIO_PERMISSION && waitingForPermission) {
            waitingForPermission = false;
            boolean granted = results.length > 0;
            for (int result : results) granted &= result == PackageManager.PERMISSION_GRANTED;
            if (granted) findAndStream();
            else showStatus("Microphone permission is required.");
        }
    }

    private void findAndStream() {
        streaming.set(true);
        streamButton.setText("Stop microphone");
        showStatus("Finding Tuk Mic on the local Wi-Fi…");
        new Thread(this::discoverPc, "tuk-mic-discovery").start();
    }

    private void discoverPc() {
        WifiManager.MulticastLock multicastLock = null;
        try {
            WifiManager wifi = (WifiManager) getApplicationContext().getSystemService(Context.WIFI_SERVICE);
            multicastLock = wifi.createMulticastLock("tuk-mic-discovery");
            multicastLock.setReferenceCounted(false);
            multicastLock.acquire();

            DatagramSocket listener = new DatagramSocket(null);
            discoverySocket = listener;
            listener.setReuseAddress(true);
            listener.bind(new InetSocketAddress(DISCOVERY_PORT));
            listener.setSoTimeout(800);
            long until = System.currentTimeMillis() + 12000;
            byte[] data = new byte[128];
            String token = null;
            InetAddress pc = null;
            int audioPort = 0;
            while (streaming.get() && System.currentTimeMillis() < until) {
                DatagramPacket packet = new DatagramPacket(data, data.length);
                try {
                    listener.receive(packet);
                } catch (java.net.SocketTimeoutException ignored) {
                    continue;
                }
                String message = new String(packet.getData(), packet.getOffset(), packet.getLength(), java.nio.charset.StandardCharsets.US_ASCII);
                String[] parts = message.split(":", -1);
                if (parts.length == 3 && parts[0].equals("TUKMIC1") && parts[1].length() == 32) {
                    token = parts[1];
                    audioPort = Integer.parseInt(parts[2]);
                    pc = packet.getAddress();
                    break;
                }
            }
            listener.close();
            discoverySocket = null;
            if (!streaming.get()) return;
            if (token == null || pc == null) throw new IllegalStateException("No Tuk Mic PC found. Start the PC receiver and check both devices are on the same Wi-Fi.");
            showStatus("Found PC · starting live mic…");
            sendAudio(pc, audioPort, token);
        } catch (Exception error) {
            if (streaming.get()) showStatus("Could not connect: " + error.getMessage());
        } finally {
            DatagramSocket pending = discoverySocket;
            if (pending != null) pending.close();
            discoverySocket = null;
            if (multicastLock != null && multicastLock.isHeld()) multicastLock.release();
            streaming.set(false);
            runOnUiThread(() -> streamButton.setText("Find PC and start mic"));
        }
    }

    private void sendAudio(InetAddress destination, int port, String tokenText) throws Exception {
        byte[] token = decodeHex(tokenText);
        int minimum = AudioRecord.getMinBufferSize(
                SAMPLE_RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT);
        if (minimum <= 0) throw new IllegalStateException("This phone cannot open a 48 kHz microphone stream.");
        AudioFormat format = new AudioFormat.Builder()
                .setSampleRate(SAMPLE_RATE)
                .setChannelMask(AudioFormat.CHANNEL_IN_MONO)
                .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                .build();
        AudioRecord localRecorder = new AudioRecord.Builder()
                .setAudioSource(MediaRecorder.AudioSource.MIC)
                .setAudioFormat(format)
                .setBufferSizeInBytes(Math.max(minimum, FRAME_BYTES * 4))
                .build();
        DatagramSocket localSocket = new DatagramSocket();
        recorder = localRecorder;
        audioSocket = localSocket;
        try {
            byte[] samples = new byte[FRAME_BYTES];
            int sequence = 0;
            localRecorder.startRecording();
            showStatus("Sending live microphone audio to PC");
            while (streaming.get()) {
                int used = 0;
                while (used < samples.length && streaming.get()) {
                    int count = localRecorder.read(samples, used, samples.length - used, AudioRecord.READ_BLOCKING);
                    if (count < 0) throw new IllegalStateException("Phone microphone read failed: " + count);
                    used += count;
                }
                if (!streaming.get() || used == 0) break;
                ByteBuffer packet = ByteBuffer.allocate(token.length + 4 + used).order(ByteOrder.BIG_ENDIAN);
                packet.put(token);
                packet.putInt(sequence++);
                packet.put(samples, 0, used);
                byte[] payload = packet.array();
                localSocket.send(new DatagramPacket(payload, payload.length, destination, port));
            }
        } finally {
            try { localRecorder.stop(); } catch (IllegalStateException ignored) { }
            localRecorder.release();
            localSocket.close();
            recorder = null;
            audioSocket = null;
        }
    }

    private byte[] decodeHex(String value) {
        if (value.length() != 32) throw new IllegalArgumentException("Invalid Tuk Mic discovery packet");
        byte[] bytes = new byte[16];
        for (int index = 0; index < bytes.length; index++) {
            int high = Character.digit(value.charAt(index * 2), 16);
            int low = Character.digit(value.charAt(index * 2 + 1), 16);
            if (high < 0 || low < 0) throw new IllegalArgumentException("Invalid Tuk Mic discovery packet");
            bytes[index] = (byte) ((high << 4) | low);
        }
        return bytes;
    }

    private void stopStreaming() {
        streaming.set(false);
        DatagramSocket discovery = discoverySocket;
        if (discovery != null) discovery.close();
        AudioRecord currentRecorder = recorder;
        if (currentRecorder != null) {
            try { currentRecorder.stop(); } catch (IllegalStateException ignored) { }
        }
        DatagramSocket currentSocket = audioSocket;
        if (currentSocket != null) currentSocket.close();
        streamButton.setText("Find PC and start mic");
        showStatus("Stopped");
    }

    private void showStatus(String message) {
        runOnUiThread(() -> status.setText(message));
    }

    @Override
    protected void onDestroy() {
        stopStreaming();
        super.onDestroy();
    }
}
