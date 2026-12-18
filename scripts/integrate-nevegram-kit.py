#!/usr/bin/env python3
"""Integrate NeveGram modules and a safe, manifest-based Plugin Center."""
from pathlib import Path, PurePosixPath
import sys
import zipfile

PLUGIN_CENTER = r'''package org.telegram.ui.mod;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Locale;

public class NeveGramPluginCenterActivity extends Activity {
    private static final int PICK_PLUGIN = 7401;
    private LinearLayout list;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        ScrollView scroll = new ScrollView(this);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        int pad = dp(20);
        root.setPadding(pad, pad, pad, pad);
        scroll.addView(root);
        setContentView(scroll);

        TextView title = new TextView(this);
        title.setText("NeveGram Plugin Center");
        title.setTextSize(24);
        title.setTextColor(0xff202124);
        root.addView(title);

        TextView note = new TextView(this);
        note.setText("Импортируйте JSON-манифест плагина из памяти телефона. Центр проверяет формат и сохраняет описание плагина. Файлы с исполняемым кодом (APK/DEX/JAR) не запускаются.");
        note.setTextSize(14);
        note.setPadding(0, dp(10), 0, dp(16));
        root.addView(note);

        Button add = new Button(this);
        add.setText("Выбрать файл плагина");
        add.setOnClickListener(v -> choosePlugin());
        root.addView(add);

        TextView installedTitle = new TextView(this);
        installedTitle.setText("Установленные плагины");
        installedTitle.setTextSize(18);
        installedTitle.setPadding(0, dp(20), 0, dp(8));
        root.addView(installedTitle);

        list = new LinearLayout(this);
        list.setOrientation(LinearLayout.VERTICAL);
        root.addView(list);
        refreshList();
    }

    private void choosePlugin() {
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.setType("*/*");
        startActivityForResult(intent, PICK_PLUGIN);
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode != PICK_PLUGIN || resultCode != RESULT_OK || data == null || data.getData() == null) return;
        Uri uri = data.getData();
        try (InputStream in = getContentResolver().openInputStream(uri);
             ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            if (in == null) throw new IllegalArgumentException("Не удалось открыть файл");
            byte[] buffer = new byte[4096];
            int count;
            int total = 0;
            while ((count = in.read(buffer)) != -1) {
                total += count;
                if (total > 65536) throw new IllegalArgumentException("Манифест слишком большой (максимум 64 КБ)");
                out.write(buffer, 0, count);
            }
            JSONObject manifest = new JSONObject(new String(out.toByteArray(), StandardCharsets.UTF_8));
            validate(manifest);
            File dir = new File(getFilesDir(), "nevegram-plugins");
            if (!dir.exists() && !dir.mkdirs()) throw new IllegalStateException("Не удалось создать каталог плагинов");
            String id = manifest.getString("id");
            java.io.FileOutputStream file = new java.io.FileOutputStream(new File(dir, id + ".json"));
            file.write(manifest.toString(2).getBytes(StandardCharsets.UTF_8));
            file.close();
            Toast.makeText(this, "Плагин добавлен в каталог", Toast.LENGTH_LONG).show();
            refreshList();
        } catch (Exception e) {
            Toast.makeText(this, "Не удалось импортировать: " + e.getMessage(), Toast.LENGTH_LONG).show();
        }
    }

    private void validate(JSONObject json) throws Exception {
        String id = json.optString("id", "");
        String name = json.optString("name", "");
        String version = json.optString("version", "");
        if (!id.matches("[A-Za-z0-9._-]{3,64}")) throw new IllegalArgumentException("Некорректный id");
        if (name.trim().isEmpty() || name.length() > 80) throw new IllegalArgumentException("Некорректное название");
        if (version.trim().isEmpty() || version.length() > 32) throw new IllegalArgumentException("Некорректная версия");
        JSONArray permissions = json.optJSONArray("permissions");
        if (permissions != null) {
            if (permissions.length() > 12) throw new IllegalArgumentException("Слишком много разрешений");
            for (int i = 0; i < permissions.length(); i++) {
                String permission = permissions.optString(i, "");
                if (!permission.matches("[a-zA-Z0-9._-]{1,64}")) throw new IllegalArgumentException("Некорректное разрешение");
            }
        }
        // Only declarative metadata is imported. No code, scripts, classes or APKs are loaded.
    }

    private void refreshList() {
        if (list == null) return;
        list.removeAllViews();
        File dir = new File(getFilesDir(), "nevegram-plugins");
        File[] files = dir.listFiles((d, name) -> name.endsWith(".json"));
        if (files == null || files.length == 0) {
            TextView empty = new TextView(this);
            empty.setText("Пока нет импортированных плагинов.");
            empty.setTextSize(14);
            list.addView(empty);
            return;
        }
        for (File file : files) {
            try {
                byte[] bytes = java.nio.file.Files.readAllBytes(file.toPath());
                JSONObject item = new JSONObject(new String(bytes, StandardCharsets.UTF_8));
                LinearLayout row = new LinearLayout(this);
                row.setOrientation(LinearLayout.VERTICAL);
                row.setPadding(0, dp(8), 0, dp(8));
                TextView label = new TextView(this);
                label.setText(item.optString("name", file.getName()) + " · " + item.optString("version", ""));
                label.setTextSize(16);
                row.addView(label);
                TextView description = new TextView(this);
                description.setText(item.optString("description", "Без описания"));
                description.setTextSize(13);
                row.addView(description);
                Button remove = new Button(this);
                remove.setText("Удалить из каталога");
                remove.setOnClickListener(v -> {
                    if (file.delete()) {
                        Toast.makeText(this, "Удалено", Toast.LENGTH_SHORT).show();
                        refreshList();
                    }
                });
                row.addView(remove);
                list.addView(row);
                View divider = new View(this);
                divider.setBackgroundColor(0xffdddddd);
                list.addView(divider, new LinearLayout.LayoutParams(-1, dp(1)));
            } catch (Exception ignored) {
                TextView invalid = new TextView(this);
                invalid.setText(file.getName() + " — повреждённый манифест");
                list.addView(invalid);
            }
        }
    }

    private int dp(float value) {
        return (int) (value * getResources().getDisplayMetrics().density + 0.5f);
    }
}
'''


HUB_ACTIVITY = r'''package org.telegram.ui.mod;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.view.Gravity;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

public class NeveGramHubActivity extends Activity {
    private LinearLayout root;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        ScrollView scroll = new ScrollView(this);
        root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        int pad = dp(18);
        root.setPadding(pad, pad, pad, pad);
        scroll.addView(root);
        setContentView(scroll);

        TextView title = new TextView(this);
        title.setText("NeveGram");
        title.setTextSize(26);
        title.setTextColor(0xff202124);
        root.addView(title);

        TextView subtitle = new TextView(this);
        subtitle.setText("Центр дополнительных функций и настроек клиента");
        subtitle.setTextSize(14);
        subtitle.setPadding(0, dp(4), 0, dp(18));
        root.addView(subtitle);

        section("Приватность", "Режим призрака, управление отображением статуса и прочтения. Доступность зависит от ограничений Telegram.");
        section("Сообщения", "Локальная история изменений, сохранение уже полученных медиа и доступные локально копии сообщений.");
        section("Скрытые чаты", "Дополнительное скрытие и защита локального доступа к чатам.");
        section("Темы и оформление", "Тёмная и светлая темы, собственные цвета, фоны, прозрачность, шрифты и сохранённые наборы оформления.");
        section("Плагины", "Каталог плагинов, импорт манифестов из файлов телефона, проверка совместимости и разрешений.");
        Button plugins = new Button(this);
        plugins.setText("Открыть Plugin Center");
        plugins.setOnClickListener(v -> startActivity(new Intent(this, NeveGramPluginCenterActivity.class)));
        root.addView(plugins);

        section("Профиль и значки", "Локальные значки профиля и дополнительные элементы оформления. Это не выдаёт настоящие Telegram-подарки или Premium.");
        section("Прокси", "Управление сохранёнными прокси и быстрый выбор подключения.");
        section("Аудио и видео", "Расшифровка речи в текст там, где поддерживается выбранный способ обработки.");
        section("Размеры и интерфейс", "Размер текста, стикеров и другие параметры отображения.");
        section("Имя устройства и клиента", "Настройка названия клиента и модели устройства, передаваемых в сведениях о сеансе, в пределах разрешённых Telegram API.");
        section("Локальная Premium-стилизация", "Дополнительные элементы интерфейса без подмены реального статуса Premium.");
    }

    private void section(String heading, String description) {
        TextView title = new TextView(this);
        title.setText(heading);
        title.setTextSize(18);
        title.setTextColor(0xff202124);
        title.setPadding(0, dp(14), 0, dp(3));
        root.addView(title);

        TextView body = new TextView(this);
        body.setText(description);
        body.setTextSize(14);
        body.setPadding(0, 0, 0, dp(6));
        root.addView(body);
    }

    private int dp(float value) {
        return (int) (value * getResources().getDisplayMetrics().density + 0.5f);
    }
}
'''

def patch_once(source: str, old: str, new: str, label: str) -> str:
    if new in source:
        return source
    if source.count(old) != 1:
        raise SystemExit(f"Could not safely locate {label} hook (found {source.count(old)} matches).")
    return source.replace(old, new, 1)

def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: integrate-nevegram-kit.py PATH_TO_TELEGRAM_FOSS", file=sys.stderr)
        return 2

    tg = Path(sys.argv[1]).resolve()
    java_root = tg / "TMessagesProj/src/main/java"
    app_loader = java_root / "org/telegram/messenger/ApplicationLoader.java"
    drawer = java_root / "org/telegram/ui/Adapters/DrawerLayoutAdapter.java"
    manifest = tg / "TMessagesProj/src/main/AndroidManifest.xml"
    archive = Path(__file__).resolve().parents[1] / "nevegram-kit.zip"

    if not java_root.is_dir() or not app_loader.is_file() or not drawer.is_file() or not manifest.is_file():
        raise SystemExit(f"Not a complete Telegram-FOSS source tree: {tg}")
    if not archive.is_file():
        raise SystemExit(f"NeveGram module archive not found: {archive}")

    prefix = PurePosixPath("nevegram-kit/android")
    copied = 0
    with zipfile.ZipFile(archive) as zf:
        for info in zf.infolist():
            member = PurePosixPath(info.filename)
            if info.is_dir() or member.parts[:len(prefix.parts)] != prefix.parts:
                continue
            relative = member.relative_to(prefix)
            if ".." in relative.parts:
                raise SystemExit(f"Unsafe archive path: {info.filename}")
            destination = java_root / Path(*relative.parts)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(zf.read(info))
            copied += 1

    required = [
        java_root / "org/telegram/messenger/mod/HistoryStore.java",
        java_root / "org/telegram/messenger/mod/plugins/PluginManager.java",
        java_root / "org/telegram/ui/mod/ModSettingsActivity.java",
    ]
    missing = [str(p) for p in required if not p.is_file()]
    if missing:
        raise SystemExit("Required NeveGram modules were not copied: " + ", ".join(missing))

    source = app_loader.read_text(encoding="utf-8")
    marker = "org.telegram.messenger.mod.plugins.PluginManager.init();"
    if marker not in source:
        anchor = """        if (applicationContext == null) {
            applicationContext = getApplicationContext();
        }"""
        injection = anchor + """

        // Initialize NeveGram's local history and bundled plugin registry.
        try {
            org.telegram.messenger.mod.HistoryStore.get();
            org.telegram.messenger.mod.plugins.PluginManager.init();
        } catch (Throwable error) {
            FileLog.e(error);
        }"""
        source = patch_once(source, anchor, injection, "ApplicationLoader initialization")
        app_loader.write_text(source, encoding="utf-8")

    center = java_root / "org/telegram/ui/mod/NeveGramPluginCenterActivity.java"
    center.parent.mkdir(parents=True, exist_ok=True)
    center.write_text(PLUGIN_CENTER, encoding="utf-8")

    hub = java_root / "org/telegram/ui/mod/NeveGramHubActivity.java"
    hub.write_text(HUB_ACTIVITY, encoding="utf-8")

    drawer_source = drawer.read_text(encoding="utf-8")
    drawer_source = patch_once(
        drawer_source,
        "import android.content.Context;",
        "import android.content.Context;\nimport android.content.Intent;",
        "DrawerLayoutAdapter Intent import"
    )
    drawer_source = patch_once(
        drawer_source,
        '        items.add(new Item(8, LocaleController.getString("Settings", R.string.Settings), settingsIcon));',
        '''        items.add(new Item(8, LocaleController.getString("Settings", R.string.Settings), settingsIcon));
        items.add(new Item(90, "NeveGram", settingsIcon).onClick(v -> {
            Intent intent = new Intent(mContext, org.telegram.ui.mod.NeveGramHubActivity.class);
            mContext.startActivity(intent);
        }));''',
        "drawer Plugin Center entry"
    )
    drawer.write_text(drawer_source, encoding="utf-8")

    manifest_source = manifest.read_text(encoding="utf-8")
    activity_tag = '''        <activity
            android:name="org.telegram.ui.mod.NeveGramPluginCenterActivity"
            android:exported="false"
            android:theme="@style/Theme.TMessages" />'''
    if "org.telegram.ui.mod.NeveGramHubActivity" not in manifest_source:
        hub_tag = '''        <activity
            android:name="org.telegram.ui.mod.NeveGramHubActivity"
            android:exported="false"
            android:theme="@style/Theme.TMessages" />'''
        if manifest_source.count("</application>") != 1:
            raise SystemExit("Could not safely locate AndroidManifest application closing tag for NeveGram hub.")
        manifest_source = manifest_source.replace("</application>", hub_tag + "\\n    </application>", 1)
        manifest.write_text(manifest_source, encoding="utf-8")

    if "org.telegram.ui.mod.NeveGramPluginCenterActivity" not in manifest_source:
        if manifest_source.count("</application>") != 1:
            raise SystemExit("Could not safely locate AndroidManifest application closing tag.")
        manifest_source = manifest_source.replace("</application>", activity_tag + "\n    </application>", 1)
        manifest.write_text(manifest_source, encoding="utf-8")

    print(f"Copied {copied} NeveGram Java module files.")
    print("Initialized HistoryStore and bundled PluginManager.")
    print("Added NeveGram hub to the navigation drawer and registered the hub and Plugin Center Activities.")
    print("Plugin Center imports validated JSON manifests only; it does not execute APK/DEX/JAR code.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
