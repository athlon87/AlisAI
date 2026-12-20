package it.alisai.app;

import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.view.View;
import android.view.ViewGroup;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        if (getBridge() == null) return;
        // da Android 15 la pagina finisce sotto l'orologio, i tasti e la tastiera: la si tiene nello spazio libero
        View decor = getWindow().getDecorView();
        decor.setBackgroundColor(0xFF03070D);
        WindowCompat.getInsetsController(getWindow(), decor).setAppearanceLightStatusBars(false);
        WindowCompat.getInsetsController(getWindow(), decor).setAppearanceLightNavigationBars(false);
        View web = getBridge().getWebView();
        ViewCompat.setOnApplyWindowInsetsListener(web, (v, w) -> {
            Insets i = w.getInsets(WindowInsetsCompat.Type.systemBars() | WindowInsetsCompat.Type.displayCutout() | WindowInsetsCompat.Type.ime());
            ViewGroup.MarginLayoutParams m = (ViewGroup.MarginLayoutParams) v.getLayoutParams();
            m.setMargins(i.left, i.top, i.right, i.bottom);
            v.setLayoutParams(m);
            return WindowInsetsCompat.CONSUMED;
        });
        ViewCompat.requestApplyInsets(web);
    }

    /** alisai://collega?u=indirizzo&c=codice, dal QR inquadrato con la fotocamera: la pagina iniziale chiede conferma. */
    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        Uri d = intent == null ? null : intent.getData();
        if (d == null || getBridge() == null || !"alisai".equals(d.getScheme()) || !"collega".equals(d.getHost())) return;
        intent.setData(null);   // il codice vale una volta: non va riletto se l'app si ricrea
        if ((intent.getFlags() & Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY) != 0) return;
        String u = d.getQueryParameter("u"), c = d.getQueryParameter("c");
        if (u == null || c == null) return;
        getBridge().getWebView().loadUrl("https://localhost/#u=" + Uri.encode(u) + "&c=" + Uri.encode(c));
    }
}
