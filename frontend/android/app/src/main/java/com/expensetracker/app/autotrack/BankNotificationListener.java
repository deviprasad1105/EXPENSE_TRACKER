package com.expensetracker.app.autotrack;

import android.app.Notification;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.os.Bundle;
import android.service.notification.NotificationListenerService;
import android.service.notification.StatusBarNotification;

import java.util.ArrayDeque;

/**
 * Notifications from bank, card and payment apps (for banks that alert in their app instead of by SMS), and from
 * email apps for the banks' email alerts (banks stop SMS for small payments). Only apps that look like finance apps
 * are read, and from email apps only emails whose sender is one of the banks on the user's accounts; chats, other
 * email and SMS apps never are. Turned on by the user in Android's "Notification access" settings, and only used
 * while "Bank app alerts" or "Bank emails" is on in the app.
 */
public class BankNotificationListener extends NotificationListenerService {
    private static final int RECENT = 50;
    // Apps re-post the same notification when it updates: send each text once
    private final ArrayDeque<String> recent = new ArrayDeque<>();
    // The connected listener, if any, so the app can let it go when bank-app notifications are switched off
    private static volatile BankNotificationListener live;

    /**
     * While Notification access is on, Android keeps the listener connected, and so the app running, all the time
     * (Samsung then lists it as a "memory resident app"). When the app doesn't read notifications (auto-tracking or
     * bank-app notifications off, or the phone unlinked), let the connection go; turning it back on asks Android to
     * connect again.
     */
    public static void stopIfOff(android.content.Context c) {
        BankNotificationListener l = live;
        if (l == null || AutoTrackStore.listenerOn(c) || android.os.Build.VERSION.SDK_INT < 24) return;
        try {
            l.requestUnbind();
        } catch (RuntimeException ignored) {
            // Already let go
        }
    }

    @Override
    public void onNotificationPosted(StatusBarNotification sbn) {
        if (sbn == null) return;
        String pkg = sbn.getPackageName();
        Notification n = sbn.getNotification();
        if (pkg == null || pkg.equals(getPackageName()) || n == null) return;
        if ((n.flags & Notification.FLAG_ONGOING_EVENT) != 0 || (n.flags & Notification.FLAG_GROUP_SUMMARY) != 0) return;
        if (BankFilter.isEmailApp(pkg, n.category)) {
            if (AutoTrackStore.emailsOn(this)) onEmail(sbn, pkg, n);
            return;
        }
        if (!AutoTrackStore.notificationsOn(this) || !BankFilter.isFinanceApp(pkg)) return;
        String body = text(n);
        if (body.isEmpty() || !BankFilter.isMoneyText(body)) return;
        if (seen(pkg + "|" + body)) return;
        AutoTrackStore.enqueue(this, appName(pkg), body, sbn.getPostTime(), "NOTIFICATION");
        UploadWorker.schedule(this);
    }

    /**
     * A new email: read only when its sender (the notification's title) is one of the user's banks and it is about
     * money. Only the sender and what the notification shows of the email (subject and first lines) are sent; not the
     * account it arrived in.
     */
    private void onEmail(StatusBarNotification sbn, String pkg, Notification n) {
        Bundle x = n.extras;
        if (x == null) return;
        CharSequence title = x.getCharSequence(Notification.EXTRA_TITLE);
        String sender = title == null ? "" : title.toString().trim();
        if (!BankFilter.isBankEmailSender(sender, AutoTrackStore.emailSenders(this))) return;
        CharSequence big = x.getCharSequence(Notification.EXTRA_BIG_TEXT);
        CharSequence text = big != null ? big : x.getCharSequence(Notification.EXTRA_TEXT);
        String body = text == null ? "" : text.toString().trim();
        if (body.isEmpty() || !BankFilter.isMoneyText(body)) return;
        if (seen(pkg + "|" + sender + "|" + body)) return;
        AutoTrackStore.enqueue(this, sender, body, sbn.getPostTime(), "EMAIL");
        UploadWorker.schedule(this);
    }

    /** Apps re-post the same notification when it updates: true if this text was sent already. */
    private boolean seen(String key) {
        synchronized (recent) {
            if (recent.contains(key)) return true;
            recent.addLast(key);
            while (recent.size() > RECENT) recent.removeFirst();
            return false;
        }
    }

    /**
     * Everything the notification says, as "Title: text". UPI apps (PhonePe, Google Pay…) put the payment in different
     * places: the title, the expanded text, inbox-style lines, the sub text, or only the ticker.
     */
    static String text(Notification n) {
        StringBuilder out = new StringBuilder();
        Bundle x = n.extras;
        if (x != null) {
            CharSequence title = x.getCharSequence(Notification.EXTRA_TITLE_BIG);
            if (title == null) title = x.getCharSequence(Notification.EXTRA_TITLE);
            CharSequence big = x.getCharSequence(Notification.EXTRA_BIG_TEXT);
            CharSequence text = big != null ? big : x.getCharSequence(Notification.EXTRA_TEXT);
            add(out, title);
            add(out, text);
            CharSequence[] lines = x.getCharSequenceArray(Notification.EXTRA_TEXT_LINES);
            if (lines != null) for (CharSequence line : lines) add(out, line);
            add(out, x.getCharSequence(Notification.EXTRA_SUB_TEXT));
            add(out, x.getCharSequence(Notification.EXTRA_SUMMARY_TEXT));
        }
        // Apps that draw their own layout often leave the fields above empty but still set the ticker
        if (!BankFilter.isMoneyText(out.toString())) add(out, n.tickerText);
        return out.toString().trim();
    }

    private static void add(StringBuilder out, CharSequence part) {
        if (part == null) return;
        String s = part.toString().trim();
        if (s.isEmpty() || out.indexOf(s) >= 0) return;
        if (out.length() > 0) out.append(out.indexOf(":") < 0 ? ": " : ". ");
        out.append(s);
    }

    @Override
    public void onListenerConnected() {
        live = this;
        if (!AutoTrackStore.listenerOn(this)) {
            stopIfOff(this);
            return;
        }
        // Connected again (after an update or a restart): send anything that waited meanwhile
        if (AutoTrackStore.enabled(this) && AutoTrackStore.queued(this) > 0) UploadWorker.schedule(this);
    }

    @Override
    public void onListenerDisconnected() {
        live = null;
        // Android unbinds the listener at times (e.g. after the app is updated): ask to be connected again, but only
        // while the app reads bank-app notifications or bank emails (else the app let it go on purpose, see stopIfOff)
        if (android.os.Build.VERSION.SDK_INT >= 24 && AutoTrackStore.listenerOn(this)) {
            requestRebind(new android.content.ComponentName(this, BankNotificationListener.class));
        }
    }

    private String appName(String pkg) {
        try {
            PackageManager pm = getPackageManager();
            ApplicationInfo info = pm.getApplicationInfo(pkg, 0);
            return String.valueOf(pm.getApplicationLabel(info));
        } catch (PackageManager.NameNotFoundException e) {
            return pkg;
        }
    }
}
