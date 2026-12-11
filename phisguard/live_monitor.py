"""
PhisGuard Live Inbox Monitor
=============================
Real-time email monitoring engine using IMAP.
Connects securely over SSL, monitors for new incoming emails,
and streams threat assessments through PhisGuardPredictor in real time.
"""

from __future__ import annotations

import email
from email import policy
from email.parser import BytesParser
import imaplib
import threading
import time
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional

from phisguard.predictor import PhisGuardPredictor
from phisguard.explainer import PhishingExplainer
from phisguard.utils import get_logger

logger = get_logger("LiveMonitor")

DEFAULT_PROVIDERS = {
    "gmail": {
        "name": "Gmail / Google Workspace",
        "host": "imap.gmail.com",
        "port": 993,
        "instructions": "Use your Google Email and an 16-character App Password (generated in Google Account -> Security -> 2-Step Verification -> App Passwords).",
    },
    "outlook": {
        "name": "Outlook / Office 365 / Hotmail",
        "host": "outlook.office365.com",
        "port": 993,
        "instructions": "Use your Microsoft Email and App Password if 2FA is active.",
    },
    "yahoo": {
        "name": "Yahoo Mail",
        "host": "imap.mail.yahoo.com",
        "port": 993,
        "instructions": "Generate an App Password in Yahoo Account Security settings.",
    },
    "custom": {
        "name": "Custom IMAP Server",
        "host": "",
        "port": 993,
        "instructions": "Enter your custom mail server host, port, and credentials.",
    },
}


class LiveEmailMonitor:
    """
    Manages active IMAP connection, background monitoring thread,
    and event dispatches for real-time threat detection.
    """

    def __init__(self, predictor: Optional[PhisGuardPredictor] = None):
        self.predictor = predictor
        self.explainer = PhishingExplainer()

        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._lock = threading.Lock()

        # Connection config
        self.email_address: str = ""
        self.host: str = ""
        self.port: int = 993
        self.provider: str = "gmail"
        self._password: str = ""

        # State & metrics
        self.is_connected: bool = False
        self.is_running: bool = False
        self.started_at: Optional[str] = None
        self.last_check_at: Optional[str] = None
        self.last_error: Optional[str] = None

        self.scanned_count: int = 0
        self.phishing_count: int = 0
        self.legit_count: int = 0

        # Memory buffer of recently scanned emails (newest first)
        self.recent_events: List[Dict[str, Any]] = []
        self.max_events: int = 50

        # Unique IDs already processed or seen at startup
        self._seen_uids: set = set()
        self._seen_message_ids: set = set()

    def test_connection(self, host: str, port: int, email_address: str, password: str) -> Dict[str, Any]:
        """Verify IMAP credentials without launching background monitor."""
        try:
            client = imaplib.IMAP4_SSL(host, port, timeout=10)
            client.login(email_address, password)
            status, _ = client.select("INBOX", readonly=True)
            client.logout()
            return {
                "success": status == "OK",
                "message": "Connected and authenticated successfully!",
            }
        except imaplib.IMAP4.error as e:
            return {"success": False, "message": f"Authentication failed: {str(e)}"}
        except Exception as e:
            return {"success": False, "message": f"Connection error: {str(e)}"}

    def start_monitoring(
        self,
        host: str,
        port: int,
        email_address: str,
        password: str,
        provider: str = "gmail",
        poll_interval_seconds: int = 15,
        scan_unread_on_start: bool = False,
    ) -> Dict[str, Any]:
        """Grant permission and start the real-time background scanner."""
        with self._lock:
            if self.is_running:
                return {"success": False, "message": "Live monitor is already active"}

            # Test credentials first
            test_res = self.test_connection(host, port, email_address, password)
            if not test_res["success"]:
                self.last_error = test_res["message"]
                return test_res

            self.host = host
            self.port = port
            self.email_address = email_address
            self._password = password
            self.provider = provider
            self.last_error = None

            self._stop_event.clear()
            self._seen_uids.clear()
            self._seen_message_ids.clear()
            self.is_connected = True
            self.is_running = True
            self.started_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            # Launch background worker
            self._thread = threading.Thread(
                target=self._monitor_loop,
                args=(poll_interval_seconds, scan_unread_on_start),
                daemon=True,
                name="PhisGuard-LiveMonitor",
            )
            self._thread.start()
            logger.info(f"Live inbox monitoring started for {email_address}")

            return {
                "success": True,
                "message": f"Live shield active! Monitoring {email_address} in real time.",
                "started_at": self.started_at,
            }

    def stop_monitoring(self) -> Dict[str, Any]:
        """Stop background email monitoring and revoke live session."""
        with self._lock:
            if not self.is_running:
                return {"success": True, "message": "Live monitor was not running"}

            self._stop_event.set()
            self.is_running = False
            self.is_connected = False
            self._password = ""  # wipe password from memory

            logger.info("Live inbox monitoring stopped")
            return {"success": True, "message": "Live monitoring stopped and session disconnected."}

    def scan_inbox_now(self, limit: int = 3) -> List[Dict[str, Any]]:
        """Fetch and scan the latest N emails from INBOX on demand."""
        if not self.host or not self.email_address or not self._password:
            raise RuntimeError("Live monitor is not configured with active credentials")

        results = []
        try:
            client = imaplib.IMAP4_SSL(self.host, self.port, timeout=15)
            client.login(self.email_address, self._password)
            client.select("INBOX", readonly=True)

            # Use UID search to get permanent unique IDs
            status, data = client.uid("SEARCH", None, "ALL")
            if status == "OK" and data[0]:
                uids = data[0].split()
                target_uids = uids[-limit:]  # most recent

                for uid_bytes in reversed(target_uids):
                    uid_str = uid_bytes.decode()
                    event = self._fetch_and_analyze(client, uid_str)
                    if event:
                        results.append(event)

            client.logout()
        except Exception as e:
            logger.error(f"Error during on-demand scan: {e}")
            raise

        return results

    def _monitor_loop(self, poll_interval: int, scan_unread_on_start: bool) -> None:
        """Background daemon polling loop."""
        client = None

        try:
            client = imaplib.IMAP4_SSL(self.host, self.port, timeout=20)
            client.login(self.email_address, self._password)
            # Open INBOX in read-only mode so email flags are not altered
            client.select("INBOX", readonly=True)

            # 1. Snapshot all existing UIDs in the mailbox so past emails are NEVER re-scanned
            status, data = client.uid("SEARCH", None, "ALL")
            if status == "OK" and data[0]:
                for uid_b in data[0].split():
                    self._seen_uids.add(uid_b.decode())
            logger.info(f"Initialized live guardian with {len(self._seen_uids)} existing inbox messages.")

            # Optional: analyze only the single latest unread email on startup if requested
            if scan_unread_on_start:
                try:
                    status, data = client.uid("SEARCH", None, "UNSEEN")
                    if status == "OK" and data[0]:
                        latest_unseen = data[0].split()[-1:]  # max 1
                        for uid_b in latest_unseen:
                            self._fetch_and_analyze(client, uid_b.decode())
                except Exception as e:
                    logger.warning(f"Initial scan notice: {e}")

            # 2. Main monitoring loop: wait poll_interval and check for NEW UIDs only
            while not self._stop_event.is_set():
                self.last_check_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

                try:
                    # Ping server & check for unseen messages using UID
                    client.noop()
                    status, data = client.uid("SEARCH", None, "UNSEEN")
                    if status == "OK" and data[0]:
                        current_uids = [u.decode() for u in data[0].split()]
                        for uid_str in current_uids:
                            # Only process if genuinely unseen before
                            if uid_str not in self._seen_uids:
                                self._seen_uids.add(uid_str)
                                self._fetch_and_analyze(client, uid_str)

                except (imaplib.IMAP4.abort, imaplib.IMAP4.error, OSError) as conn_err:
                    logger.warning(f"IMAP connection dropped ({conn_err}). Reconnecting...")
                    time.sleep(5)
                    try:
                        client = imaplib.IMAP4_SSL(self.host, self.port, timeout=20)
                        client.login(self.email_address, self._password)
                        client.select("INBOX", readonly=True)
                        logger.info("IMAP reconnected successfully.")
                    except Exception as re_err:
                        self.last_error = str(re_err)
                        logger.error(f"Failed to reconnect: {re_err}")

                # Sleep in increments of 1 second for responsive cancellation
                for _ in range(max(poll_interval, 10)):
                    if self._stop_event.is_set():
                        break
                    time.sleep(1)

        except Exception as e:
            logger.error(f"Live monitor encountered fatal error: {e}")
            self.last_error = str(e)
        finally:
            self.is_running = False
            self.is_connected = False
            if client:
                try:
                    client.logout()
                except Exception:
                    pass

    def _fetch_and_analyze(self, client: imaplib.IMAP4_SSL, msg_uid: str) -> Optional[Dict[str, Any]]:
        """Fetch raw email by UID without marking it read, run PhisGuardPredictor, and record result."""
        try:
            # Use BODY.PEEK[] so the email is NOT marked as read on Gmail
            status, data = client.uid("FETCH", msg_uid.encode(), "(BODY.PEEK[])")
            if status != "OK" or not data or not data[0]:
                return None

            raw_bytes = None
            for part in data:
                if isinstance(part, tuple) and len(part) >= 2:
                    raw_bytes = part[1]
                    break

            if not raw_bytes:
                return None

            # Parse email
            msg = BytesParser(policy=policy.default).parsebytes(raw_bytes)
            message_id = str(msg.get("Message-ID", "")).strip()

            # Prevent duplicate processing of the same Message-ID
            if message_id and message_id in self._seen_message_ids:
                return None
            if message_id:
                self._seen_message_ids.add(message_id)

            subject = str(msg.get("Subject", "(No Subject)")).strip()
            sender = str(msg.get("From", "(Unknown Sender)")).strip()
            date_str = str(msg.get("Date", "")).strip()

            # Predict threat directly from raw RFC 822 bytes
            if self.predictor is None:
                self.predictor = PhisGuardPredictor()
                try:
                    self.predictor.load()
                except Exception:
                    pass

            pred_result = self.predictor.predict_bytes(raw_bytes)
            pred_dict = pred_result.to_dict()

            readable_text = pred_dict.get("email_metadata", {}).get("readable_text", "")
            explanation = self.explainer.explain(pred_dict, readable_text)

            event = {
                "id": f"{msg_uid}_{message_id[-12:]}" if message_id else msg_uid,
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "email_date": date_str,
                "subject": subject,
                "sender": sender,
                "is_phishing": pred_result.is_phishing,
                "confidence": pred_result.confidence,
                "risk_level": pred_result.risk_level,
                "model_scores": pred_result.model_scores,
                "top_features": pred_dict.get("top_features", []),
                "indicators": explanation.get("indicators", []),
                "recommendations": explanation.get("recommendations", []),
                "summary": explanation.get("summary", ""),
                "urls": pred_dict.get("url_analysis", {}).get("urls", []),
                "total_urls": pred_dict.get("url_analysis", {}).get("total_urls", 0),
            }

            # Update metrics safely
            with self._lock:
                self.scanned_count += 1
                if pred_result.is_phishing:
                    self.phishing_count += 1
                else:
                    self.legit_count += 1

                self.recent_events.insert(0, event)
                if len(self.recent_events) > self.max_events:
                    self.recent_events.pop()

            logger.info(
                f"[LIVE GUARD SCAN] New Email: '{subject[:35]}' | "
                f"Verdict: {'🚨 PHISHING' if pred_result.is_phishing else '✅ LEGIT'} "
                f"({pred_result.confidence:.1%})"
            )

            return event

        except Exception as e:
            logger.error(f"Error processing message UID {msg_uid}: {e}")
            return None

    def get_status(self) -> Dict[str, Any]:
        """Return live monitor status and threat telemetry."""
        return {
            "is_running": self.is_running,
            "is_connected": self.is_connected,
            "email_address": self.email_address,
            "provider": self.provider,
            "host": self.host,
            "started_at": self.started_at,
            "last_check_at": self.last_check_at,
            "last_error": self.last_error,
            "metrics": {
                "scanned_count": self.scanned_count,
                "phishing_count": self.phishing_count,
                "legit_count": self.legit_count,
                "threat_ratio": round(self.phishing_count / max(self.scanned_count, 1) * 100, 1),
            },
            "recent_events": self.recent_events[:15],
        }


# Singleton monitor instance
LIVE_MONITOR = LiveEmailMonitor()
