#!/usr/bin/env python3
"""Integrate NeveGram modules and a safe, manifest-based Plugin Center."""
from pathlib import Path, PurePosixPath
import sys
import zipfile

PLUGIN_CENTER = r'''package org.telegram.ui.mod;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.SharedPreferences;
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
        JSONArray actions = json.optJSONArray("actions");
        if (actions != null) {
            if (actions.length() > 10) throw new IllegalArgumentException("Слишком много действий");
            for (int i = 0; i < actions.length(); i++) {
                JSONObject action = actions.optJSONObject(i);
                if (action == null) throw new IllegalArgumentException("Действие должно быть объектом");
                String type = action.optString("type", "");
                String label = action.optString("label", "");
                if (!label.matches(".{1,48}")) throw new IllegalArgumentException("Некорректное название действия");
                if (!type.equals("show_message") && !type.equals("copy_text") &&
                    !type.equals("open_https") && !type.equals("toggle_setting")) {
                    throw new IllegalArgumentException("Неподдерживаемый тип действия: " + type);
                }
                String value = action.optString("value", "");
                if (value.length() > 2048) throw new IllegalArgumentException("Слишком длинное значение действия");
                if (type.equals("toggle_setting") && !action.optString("key", "").matches("[A-Za-z0-9._-]{1,48}")) {
                    throw new IllegalArgumentException("Некорректный ключ настройки");
                }
            }
        }
        // Only declarative actions from the built-in allowlist are executed. No APK/DEX/JAR or arbitrary code is loaded.
    }

    private void runPluginAction(JSONObject action) {
        String type = action.optString("type", "");
        String value = action.optString("value", "");
        try {
            if ("show_message".equals(type)) {
                new AlertDialog.Builder(this).setTitle(action.optString("label", "Плагин"))
                    .setMessage(value).setPositiveButton("OK", null).show();
            } else if ("copy_text".equals(type)) {
                ClipboardManager clipboard = (ClipboardManager) getSystemService(CLIPBOARD_SERVICE);
                clipboard.setPrimaryClip(ClipData.newPlainText("NeveGram plugin", value));
                Toast.makeText(this, "Текст скопирован", Toast.LENGTH_SHORT).show();
            } else if ("open_https".equals(type)) {
                Uri uri = Uri.parse(value);
                if (!"https".equalsIgnoreCase(uri.getScheme()) || uri.getHost() == null) {
                    throw new IllegalArgumentException("Разрешены только HTTPS-ссылки");
                }
                startActivity(new Intent(Intent.ACTION_VIEW, uri));
            } else if ("toggle_setting".equals(type)) {
                String key = action.getString("key");
                SharedPreferences prefs = getSharedPreferences("nevegram_plugin_settings", MODE_PRIVATE);
                boolean enabled = !prefs.getBoolean(key, false);
                prefs.edit().putBoolean(key, enabled).apply();
                Toast.makeText(this, action.optString("label", key) + ": " + (enabled ? "включено" : "выключено"), Toast.LENGTH_SHORT).show();
            }
        } catch (Exception e) {
            Toast.makeText(this, "Ошибка действия: " + e.getMessage(), Toast.LENGTH_LONG).show();
        }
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
                JSONArray actions = item.optJSONArray("actions");
                if (actions != null) {
                    for (int i = 0; i < actions.length(); i++) {
                        JSONObject action = actions.optJSONObject(i);
                        if (action == null) continue;
                        Button run = new Button(this);
                        run.setText(action.optString("label", "Запустить"));
                        run.setOnClickListener(v -> runPluginAction(action));
                        row.addView(run);
                    }
                }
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

import android.content.Context;
import android.content.Intent;
import android.graphics.Color;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;

import androidx.annotation.NonNull;
import androidx.recyclerview.widget.LinearLayoutManager;
import androidx.recyclerview.widget.RecyclerView;

import org.telegram.messenger.LocaleController;
import org.telegram.messenger.R;
import org.telegram.ui.ActionBar.ActionBar;
import org.telegram.ui.ActionBar.BaseFragment;
import org.telegram.ui.ActionBar.Theme;
import org.telegram.ui.Cells.HeaderCell;
import org.telegram.ui.Cells.TextSettingsCell;
import org.telegram.ui.Components.LayoutHelper;
import org.telegram.ui.Components.RecyclerListView;
import org.telegram.ui.ThemeActivity;
import org.telegram.ui.PrivacySettingsActivity;
import org.telegram.ui.ProxySettingsActivity;

import java.util.ArrayList;

public class NeveGramHubActivity extends BaseFragment {
    private RecyclerListView listView;
    private final ArrayList<Row> rows = new ArrayList<>();

    private static class Row {
        final String title;
        final boolean header;
        final int action;
        Row(String title, boolean header, int action) {
            this.title = title;
            this.header = header;
            this.action = action;
        }
    }

    @Override
    public View createView(Context context) {
        actionBar.setBackButtonImage(R.drawable.ic_ab_back);
        actionBar.setAllowOverlayTitle(true);
        actionBar.setTitle("NeveGram");
        actionBar.setActionBarMenuOnItemClick(new ActionBar.ActionBarMenuOnItemClick() {
            @Override
            public void onItemClick(int id) {
                if (id == -1) finishFragment();
            }
        });

        rows.clear();
        addHeader("Приватность");
        addRow("Режим призрака и настройки NeveGram", 1);
        addHeader("Внешний вид");
        addRow("Темы и оформление", 2);
        addHeader("Подключение");
        addRow("Прокси", 3);
        addHeader("Дополнительно");
        addRow("Центр плагинов", 4);
        addRow("История сообщений", 0);
        addRow("Скрытые чаты", 0);
        addRow("Профиль и значки", 0);
        addRow("Расшифровка аудио и видео", 0);
        addRow("Размеры текста и стикеров", 0);
        addRow("Имя устройства и клиента", 0);
        addRow("Локальное оформление Premium", 0);

        FrameLayout frame = new FrameLayout(context);
        frame.setBackgroundColor(Theme.getColor(Theme.key_windowBackgroundGray));
        listView = new RecyclerListView(context);
        listView.setLayoutManager(new LinearLayoutManager(context));
        listView.setVerticalScrollBarEnabled(false);
        listView.setAdapter(new HubAdapter(context));
        frame.addView(listView, LayoutHelper.createFrame(LayoutHelper.MATCH_PARENT, LayoutHelper.MATCH_PARENT));
        listView.setOnItemClickListener((view, position) -> {
            if (position < 0 || position >= rows.size()) return;
            Row row = rows.get(position);
            if (row.header) return;
            if (row.action == 1 || row.action == 2) {
                presentFragment(new org.telegram.ui.mod.ModSettingsActivity());
            } else if (row.action == 3) {
                presentFragment(new ProxySettingsActivity());
            } else if (row.action == 4) {
                Intent intent = new Intent(getParentActivity(), NeveGramPluginCenterActivity.class);
                getParentActivity().startActivity(intent);
            } else {
                org.telegram.ui.ActionBar.AlertDialog.Builder builder =
                    new org.telegram.ui.ActionBar.AlertDialog.Builder(getParentActivity());
                builder.setTitle(row.title);
                builder.setMessage("Этот модуль ещё не подключён к механизмам Telegram. Здесь не будет фиктивного переключателя — функция появится после полноценной интеграции и проверки.");
                builder.setPositiveButton(LocaleController.getString("OK"), null);
                showDialog(builder.create());
            }
        });
        fragmentView = frame;
        return fragmentView;
    }

    private void addHeader(String title) { rows.add(new Row(title, true, 0)); }
    private void addRow(String title, int action) { rows.add(new Row(title, false, action)); }

    private class HubAdapter extends RecyclerView.Adapter<RecyclerView.ViewHolder> {
        private final Context context;
        HubAdapter(Context context) { this.context = context; }

        @Override
        public int getItemViewType(int position) { return rows.get(position).header ? 0 : 1; }

        @NonNull
        @Override
        public RecyclerView.ViewHolder onCreateViewHolder(@NonNull ViewGroup parent, int type) {
            View view;
            if (type == 0) {
                view = new HeaderCell(context);
                view.setBackgroundColor(Theme.getColor(Theme.key_windowBackgroundWhite));
            } else {
                view = new TextSettingsCell(context);
                view.setBackgroundColor(Theme.getColor(Theme.key_windowBackgroundWhite));
            }
            return new RecyclerListView.Holder(view);
        }

        @Override
        public void onBindViewHolder(@NonNull RecyclerView.ViewHolder holder, int position) {
            Row row = rows.get(position);
            if (row.header) {
                ((HeaderCell) holder.itemView).setText(row.title);
            } else {
                ((TextSettingsCell) holder.itemView).setText(row.title, true);
            }
        }

        @Override
        public int getItemCount() { return rows.size(); }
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

    # Wire NeveGram behavior into the Telegram-FOSS request/send pipeline.
    ghost = java_root / "org/telegram/messenger/mod/GhostMode.java"
    ghost_source = ghost.read_text(encoding="utf-8")
    ghost_source = patch_once(ghost_source,
        "    private static final ThreadLocal<Boolean> bypass = new ThreadLocal<>();",
        "    private static final java.util.Set<TLObject> bypass = java.util.Collections.newSetFromMap(new java.util.IdentityHashMap<>());",
        "GhostMode one-shot bypass storage")
    ghost_source = patch_once(ghost_source,
        "        if (request == null || Boolean.TRUE.equals(bypass.get())) {\n            return false;\n        }",
        "        if (request == null) {\n            return false;\n        }\n        synchronized (bypass) {\n            if (bypass.remove(request)) return false;\n        }",
        "GhostMode bypass check")
    ghost_source = patch_once(ghost_source,
        "        bypass.set(Boolean.TRUE);\n        try {\n            ConnectionsManager.getInstance(account).sendRequest(request, (response, error) -> { });\n        } finally {\n            bypass.remove();\n        }",
        "        synchronized (bypass) { bypass.add(request); }\n        ConnectionsManager.getInstance(account).sendRequest(request, (response, error) -> { });",
        "GhostMode delayed read flush")
    ghost.write_text(ghost_source, encoding="utf-8")

    connections = java_root / "org/telegram/tgnet/ConnectionsManager.java"
    connections_source = connections.read_text(encoding="utf-8")
    connections_source = patch_once(connections_source,
        "    private void sendRequestInternal(TLObject object, RequestDelegate onComplete, RequestDelegateTimestamp onCompleteTimestamp, QuickAckDelegate onQuickAck, WriteToSocketDelegate onWriteToSocket, int flags, int datacenterId, int connectionType, boolean immediate, int requestToken) {",
        "    private void sendRequestInternal(TLObject object, RequestDelegate onComplete, RequestDelegateTimestamp onCompleteTimestamp, QuickAckDelegate onQuickAck, WriteToSocketDelegate onWriteToSocket, int flags, int datacenterId, int connectionType, boolean immediate, int requestToken) {\n        if (org.telegram.messenger.mod.GhostMode.shouldBlock(object)) return;",
        "ConnectionsManager request interception")
    connections.write_text(connections_source, encoding="utf-8")

    send_helper = java_root / "org/telegram/messenger/SendMessagesHelper.java"
    send_source = send_helper.read_text(encoding="utf-8")
    send_source = patch_once(send_source,
        "        long peer = sendMessageParams.peer;",
        "        long peer = sendMessageParams.peer;\n        org.telegram.messenger.mod.GhostMode.flush(currentAccount, peer);",
        "SendMessagesHelper delayed read flush")
    send_helper.write_text(send_source, encoding="utf-8")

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
        '        items.add(new Item(8, LocaleController.getString("Settings", R.string.Settings), settingsIcon));',
        '''        items.add(new Item(8, LocaleController.getString("Settings", R.string.Settings), settingsIcon));
        items.add(new Item(90, "NeveGram", settingsIcon));''',
        "native NeveGram drawer entry"
    )
    drawer.write_text(drawer_source, encoding="utf-8")

    launch = java_root / "org/telegram/ui/LaunchActivity.java"
    launch_source = launch.read_text(encoding="utf-8")
    launch_source = patch_once(
        launch_source,
        '                } else if (id == 8) {\n                    openSettings(false);',
        '''                } else if (id == 90) {
                    presentFragment(new org.telegram.ui.mod.NeveGramHubActivity());
                    drawerLayoutContainer.closeDrawer(false);
                } else if (id == 8) {
                    openSettings(false);''',
        "LaunchActivity NeveGram navigation"
    )
    launch.write_text(launch_source, encoding="utf-8")

    manifest_source = manifest.read_text(encoding="utf-8")
    activity_tag = '''        <activity
            android:name="org.telegram.ui.mod.NeveGramPluginCenterActivity"
            android:exported="false"
            android:theme="@style/Theme.TMessages" />'''
    # NeveGramHubActivity is a Telegram BaseFragment, not an Android Activity.
    if "org.telegram.ui.mod.NeveGramPluginCenterActivity" not in manifest_source:
        if manifest_source.count("</application>") != 1:
            raise SystemExit("Could not safely locate AndroidManifest application closing tag.")
        manifest_source = manifest_source.replace("</application>", activity_tag + "\n    </application>", 1)
        manifest.write_text(manifest_source, encoding="utf-8")

    print(f"Copied {copied} NeveGram Java module files.")
    print("Initialized HistoryStore and bundled PluginManager.")
    print("Connected GhostMode request filtering and delayed-read flush hooks.")
    print("Added a Telegram-native NeveGram settings screen to the navigation drawer; existing Telegram privacy, theme and proxy pages are linked. Plugin Center remains a separate Activity.")
    print("Plugin Center imports validated JSON manifests only; it does not execute APK/DEX/JAR code.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
