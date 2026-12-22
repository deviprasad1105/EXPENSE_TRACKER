package com.expensetracker.app.autotrack;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * What the background parts need without the app open: where to send, the phone's token, what to read, and messages
 * waiting to be sent (kept until the server has them, so nothing is lost while offline).
 */
public final class AutoTrackStore {
    private static final String PREFS = "autotrack";
    private static final int MAX_QUEUE = 2000;
    private static final Object LOCK = new Object();

    private AutoTrackStore() {}

    private static SharedPreferences prefs(Context c) {
        return c.getApplicationContext().getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    /**
     * emails: read bank emails' notifications; senders: the words (bank names, lower case, one per line) an email's
     * sender must contain to be read, from the banks on the user's accounts. Null leaves either as it was.
     */
    public static void configure(Context c, String apiBase, String token, boolean enabled, boolean sms, boolean notifications,
                                 Boolean emails, String senders, boolean setToken) {
        SharedPreferences.Editor e = prefs(c).edit()
            .putBoolean("enabled", enabled).putBoolean("sms", sms).putBoolean("notifications", notifications);
        if (emails != null) e.putBoolean("emails", emails);
        if (senders != null) e.putString("email_senders", senders);
        if (apiBase != null) e.putString("api_base", apiBase);
        if (setToken) {
            if (token == null) e.remove("token"); else e.putString("token", token);
        }
        e.apply();
    }

    public static boolean linked(Context c) { return prefs(c).getString("token", null) != null; }
    public static boolean enabled(Context c) { return prefs(c).getBoolean("enabled", false) && linked(c); }
    public static boolean smsOn(Context c) { return enabled(c) && prefs(c).getBoolean("sms", true); }
    public static boolean notificationsOn(Context c) { return enabled(c) && prefs(c).getBoolean("notifications", false); }
    /** Bank emails are read only when some bank is on the user's accounts. */
    public static boolean emailsOn(Context c) { return enabled(c) && prefs(c).getBoolean("emails", false) && !emailSenders(c).isEmpty(); }
    /** The notification listener is needed: for bank-app alerts or for bank emails. */
    public static boolean listenerOn(Context c) { return notificationsOn(c) || emailsOn(c); }

    public static java.util.List<String> emailSenders(Context c) {
        java.util.List<String> out = new java.util.ArrayList<>();
        for (String w : prefs(c).getString("email_senders", "").split("\n")) {
            String t = w.trim().toLowerCase(java.util.Locale.ROOT);
            if (!t.isEmpty()) out.add(t);
        }
        return out;
    }
    public static String apiBase(Context c) { return prefs(c).getString("api_base", null); }
    public static String token(Context c) { return prefs(c).getString("token", null); }

    /** The phone was unlinked on the server: stop until the app links it again. */
    public static void unlink(Context c) {
        prefs(c).edit().remove("token").putBoolean("enabled", false).apply();
    }

    public static void enqueue(Context c, String sender, String body, long receivedMs, String source) {
        synchronized (LOCK) {
            JSONArray q = queue(c);
            try {
                JSONObject m = new JSONObject();
                m.put("sender", sender == null ? JSONObject.NULL : sender);
                m.put("body", body.length() > 2000 ? body.substring(0, 2000) : body);
                m.put("received_ms", receivedMs);
                m.put("source", source);
                q.put(m);
            } catch (JSONException ignored) {
                return;
            }
            // Oldest dropped first if the phone was offline for a very long time
            while (q.length() > MAX_QUEUE) q.remove(0);
            // commit, not apply: the process may be stopped right after a message arrives
            prefs(c).edit().putString("queue", q.toString()).commit();
        }
    }

    /**
     * The oldest `max` waiting messages, left in the queue: they are removed with drop() only once the server has
     * them, so nothing is lost if Android stops the app while sending.
     */
    public static JSONArray peek(Context c, int max) {
        synchronized (LOCK) {
            JSONArray q = queue(c), out = new JSONArray();
            for (int i = 0; i < q.length() && i < max; i++) out.put(q.opt(i));
            return out;
        }
    }

    /** Remove the oldest `n` messages (the ones just sent). New ones are only ever added at the end. */
    public static void drop(Context c, int n) {
        synchronized (LOCK) {
            JSONArray q = queue(c), rest = new JSONArray();
            for (int i = n; i < q.length(); i++) rest.put(q.opt(i));
            prefs(c).edit().putString("queue", rest.toString()).commit();
        }
    }

    public static int queued(Context c) {
        synchronized (LOCK) {
            return queue(c).length();
        }
    }

    private static JSONArray queue(Context c) {
        try {
            return new JSONArray(prefs(c).getString("queue", "[]"));
        } catch (JSONException e) {
            return new JSONArray();
        }
    }

    /** A page the app should open next (set when a notification is tapped). */
    public static void setRoute(Context c, String route) { prefs(c).edit().putString("route", route).apply(); }

    public static String takeRoute(Context c) {
        String r = prefs(c).getString("route", null);
        if (r != null) prefs(c).edit().remove("route").apply();
        return r;
    }
}
