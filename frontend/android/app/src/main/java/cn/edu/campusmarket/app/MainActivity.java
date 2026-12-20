package cn.edu.campusmarket.app;

import android.graphics.Color;
import android.os.Bundle;
import android.view.View;
import androidx.activity.EdgeToEdge;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        EdgeToEdge.enable(this);

        // targetSdk 37 在 Android 16 上强制 edge-to-edge，系统栏会盖在 WebView 上。
        // 在原生容器给顶部状态栏和刘海留出安全区，JavaScript 侧不依赖 env(safe-area-inset-top)。
        View content = findViewById(android.R.id.content);
        content.setBackgroundColor(Color.parseColor("#F7F2E9"));
        ViewCompat.setOnApplyWindowInsetsListener(content, (view, windowInsets) -> {
            Insets insets = windowInsets.getInsets(
                WindowInsetsCompat.Type.statusBars() | WindowInsetsCompat.Type.displayCutout()
            );
            view.setPadding(0, insets.top, 0, 0);
            return windowInsets;
        });
        ViewCompat.requestApplyInsets(content);
    }
}
