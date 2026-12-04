#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Automated Test Suite for Loon Rules
Validates syntax, strategy neutrality, isolation, fail-stop on single-rule upstream,
real-engine cross-ruleset conflict detection, build idempotence, Gemini iOS precision,
Google Drive shared API protection, minimal APNs, and diagnostic manifest validity.
Author: o-ocn
License: GPL-2.0
"""

import os
import sys
import re
import unittest
import tempfile
import shutil
import json
import hashlib
import ipaddress
import urllib.request
import urllib.error
import yaml
import copy
from unittest.mock import patch, MagicMock

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST_DIR = os.path.join(BASE_DIR, "dist")
SOURCES_FILE = os.path.join(BASE_DIR, "sources.yml")
DIAGNOSTICS_DIST_DIR = os.path.join(DIST_DIR, "diagnostics")

sys.path.insert(0, os.path.join(BASE_DIR, "scripts"))
import build
import simulate_hit

TEST_TMP_DIR = os.path.join(BASE_DIR, ".test_tmp")
os.makedirs(TEST_TMP_DIR, exist_ok=True)

SUPPORTED_TYPES = {
    "DOMAIN",
    "DOMAIN-SUFFIX",
    "DOMAIN-KEYWORD",
    "IP-CIDR",
    "IP-CIDR6",
    "USER-AGENT",
    "IP-ASN",
    "URL-REGEX",
    "GEOIP"
}

EXPECTED_RULESETS = {
    "AI-Overseas.lsr",
    "AI-China-Direct.lsr",
    "GoogleDrive.lsr",
    "Google.lsr",
    "YouTube.lsr",
    "OneDrive.lsr",
    "Telegram.lsr",
    "Twitter.lsr",
    "Discord.lsr",
    "Apple-Push.lsr",
    "Apple-Direct.lsr",
    "Apple-Media.lsr",
    "TestFlight.lsr",
    "China-Direct.lsr",
    "China-GeoIP.lsr",
    "Lan.lsr",
    "PayPal.lsr",
    "Gaming.lsr",
    "GitHub.lsr"
}

class TestLoonRulesSuite(unittest.TestCase):

    def setUp(self):
        self.lsr_files = [f for f in os.listdir(DIST_DIR) if f.endswith(".lsr")]
        self.assertEqual(len(self.lsr_files), 19, f"Expected exactly 19 .lsr files, found {len(self.lsr_files)}")
        self.assertEqual(EXPECTED_RULESETS, set(self.lsr_files), f"Ruleset mismatch: diff={EXPECTED_RULESETS ^ set(self.lsr_files)}")

    def test_01_syntax_and_encoding(self):
        """Verify each line in every .lsr complies with Loon format."""
        for fname in self.lsr_files:
            fpath = os.path.join(DIST_DIR, fname)
            with open(fpath, "r", encoding="utf-8") as f:
                lines = f.readlines()
            for line_idx, line in enumerate(lines, 1):
                clean = line.strip()
                if not clean or clean.startswith("#"):
                    continue
                parts = [p.strip() for p in clean.split(",")]
                rtype = parts[0].upper()
                self.assertIn(rtype, SUPPORTED_TYPES, f"Invalid rule type '{rtype}' in {fname}:{line_idx}")
                self.assertTrue(len(parts) >= 2, f"Missing rule value in {fname}:{line_idx}")

    def test_02_policy_neutrality_across_all_lsr(self):
        """Verify all generated .lsr files are strictly policy-neutral."""
        forbidden_policies = [
            "DIRECT", "PROXY", "REJECT",
            "HK", "US", "JP", "VMISS", "FINAL", "Apple Push"
        ]
        for fname in self.lsr_files:
            fpath = os.path.join(DIST_DIR, fname)
            with open(fpath, "r", encoding="utf-8") as f:
                content = f.read()

            # Header check: must NOT have # RECOMMENDED POLICY:
            self.assertNotIn("# RECOMMENDED POLICY:", content, f"Policy recommendation found in {fname}")

            for line_idx, line in enumerate(content.splitlines(), 1):
                clean = line.strip()
                if not clean or clean.startswith("#"):
                    continue
                parts = [p.strip() for p in clean.split(",")]
                # Rule format must be TYPE,VALUE or TYPE,VALUE,no-resolve
                if len(parts) > 2:
                    for extra in parts[2:]:
                        self.assertEqual(extra.lower(), "no-resolve", f"Forbidden policy or action '{extra}' in {fname}:{line_idx}")

    def test_03_ai_overseas_sync_and_gemini_ios_precision(self):
        """Verify AI-Overseas has upstream sync + custom Gemini iOS and blocks broad parent domains."""
        ai_path = os.path.join(DIST_DIR, "AI-Overseas.lsr")
        self.assertTrue(os.path.isfile(ai_path), "AI-Overseas.lsr missing")
        with open(ai_path, "r", encoding="utf-8") as f:
            content = f.read()

        # Must contain verified AI domains from upstream & custom
        self.assertIn("openai.com", content)
        self.assertIn("chatgpt.com", content)
        self.assertIn("claude.ai", content)
        self.assertIn("anthropic.com", content)
        self.assertIn("gemini.google.com", content)
        self.assertIn("grok.com", content)
        self.assertIn("x.ai", content)
        self.assertIn("muse.ai", content)

        # Gemini iOS specific endpoints
        self.assertIn("webchannel-robinfrontend-pa.googleapis.com", content)
        self.assertIn("robinfrontend-pa.googleapis.com", content)
        self.assertIn("geminiweb-pa.googleapis.com", content)
        self.assertIn("gemini.gstatic.com", content)
        self.assertIn("cloudcode-pa.googleapis.com", content)
        self.assertIn("aistudio.google.com", content)

        # Strict prohibitions: broad domains & shared infrastructure
        forbidden_rules = [
            "DOMAIN-SUFFIX,google.com",
            "DOMAIN-SUFFIX,googleapis.com",
            "DOMAIN-SUFFIX,googleusercontent.com",
            "DOMAIN-SUFFIX,twitter.com",
            "DOMAIN-SUFFIX,x.com",
            "DOMAIN-SUFFIX,meta.com",
            "DOMAIN-SUFFIX,meta.ai",
            "DOMAIN-SUFFIX,metaaivm.com",
            "DOMAIN-SUFFIX,facebook.com",
            "DOMAIN-SUFFIX,instagram.com",
            "DOMAIN-SUFFIX,whatsapp.com",
            "DOMAIN-SUFFIX,stripe.com",
            "DOMAIN-SUFFIX,auth0.com",
            "DOMAIN-SUFFIX,sentry.io",
            "DOMAIN-SUFFIX,intercom.io",
            "DOMAIN-SUFFIX,launchdarkly.com",
            "IP-ASN,20473",
            "DOMAIN,www.googleapis.com",
            "DOMAIN-KEYWORD,openai"
        ]
        for fb in forbidden_rules:
            self.assertNotIn(fb, content, f"Violation: '{fb}' found in AI-Overseas.lsr! Must be scoped.")

    def test_04_ai_china_direct_policy_neutral(self):
        """Ensure DeepSeek is in AI-China-Direct without hardcoded DIRECT action."""
        china_ai_path = os.path.join(DIST_DIR, "AI-China-Direct.lsr")
        self.assertTrue(os.path.isfile(china_ai_path), "AI-China-Direct.lsr missing")
        with open(china_ai_path, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("deepseek.com", content)
        self.assertNotIn("openai.com", content)
        self.assertNotIn("claude.ai", content)
        for line in content.splitlines():
            if line.strip() and not line.strip().startswith("#"):
                self.assertNotIn(",DIRECT", line, f"Policy action hardcoded in AI-China-Direct: {line}")

    def test_05_google_drive_shared_api_and_youtube_segregation(self):
        """Verify www.googleapis.com is strictly segregated from AI and Drive."""
        drive_path = os.path.join(DIST_DIR, "GoogleDrive.lsr")
        ai_path = os.path.join(DIST_DIR, "AI-Overseas.lsr")
        yt_path = os.path.join(DIST_DIR, "YouTube.lsr")
        google_path = os.path.join(DIST_DIR, "Google.lsr")

        with open(drive_path, "r", encoding="utf-8") as f:
            drive_c = f.read()
        with open(ai_path, "r", encoding="utf-8") as f:
            ai_c = f.read()
        with open(yt_path, "r", encoding="utf-8") as f:
            yt_c = f.read()
        with open(google_path, "r", encoding="utf-8") as f:
            google_c = f.read()

        # www.googleapis.com must NOT be in AI or Drive
        self.assertNotIn("www.googleapis.com", ai_c)
        self.assertNotIn("www.googleapis.com", drive_c)
        self.assertNotIn("ws.audioscrobbler.com", drive_c)

        # Drive explicit domains in GoogleDrive
        self.assertIn("drive.google.com", drive_c)
        self.assertIn("googledrive.com", drive_c)

        # YouTube segregation
        self.assertIn("youtube.com", yt_c)
        self.assertIn("googlevideo.com", yt_c)
        self.assertNotIn("googledrive.com", google_c)

    def test_06_apple_push_minimal_and_testflight_isolation(self):
        """Verify Apple-Push is minimal official APNs and TestFlight is separate."""
        push_path = os.path.join(DIST_DIR, "Apple-Push.lsr")
        direct_path = os.path.join(DIST_DIR, "Apple-Direct.lsr")
        tf_path = os.path.join(DIST_DIR, "TestFlight.lsr")

        with open(push_path, "r", encoding="utf-8") as f:
            push_c = f.read()
        with open(direct_path, "r", encoding="utf-8") as f:
            direct_c = f.read()
        with open(tf_path, "r", encoding="utf-8") as f:
            tf_c = f.read()

        # Apple-Push must contain push.apple.com and official Apple APNs CIDRs (Apple Doc 102266)
        self.assertIn("push.apple.com", push_c)
        # Official 5 IPv4 CIDR blocks
        self.assertIn("17.249.0.0/16", push_c)
        self.assertIn("17.252.0.0/16", push_c)
        self.assertIn("17.57.144.0/22", push_c)
        self.assertIn("17.188.128.0/18", push_c)
        self.assertIn("17.188.20.0/23", push_c)

        # Official 4 IPv6 CIDR blocks (including official a44)
        self.assertIn("2620:149:a44::/48", push_c)
        self.assertIn("2403:300:a42::/48", push_c)
        self.assertIn("2403:300:a51::/48", push_c)
        self.assertIn("2a01:b740:a42::/48", push_c)

        # Prohibit typo a40 and broad Apple networks
        self.assertNotIn("2620:149:a40::/48", push_c)
        self.assertNotIn("17.0.0.0/8", push_c)
        self.assertNotIn("DOMAIN-SUFFIX,apple.com", push_c)
        self.assertNotIn("DOMAIN-SUFFIX,icloud.com", push_c)

        # TestFlight isolation
        self.assertIn("testflight.apple.com", tf_c)
        self.assertNotIn("testflight.apple.com", direct_c)

    def test_07_grok_and_muse_isolation(self):
        """Verify Grok is separate from Twitter, and Muse does not expand to Meta platforms."""
        ai_path = os.path.join(DIST_DIR, "AI-Overseas.lsr")
        twitter_path = os.path.join(DIST_DIR, "Twitter.lsr")

        with open(ai_path, "r", encoding="utf-8") as f:
            ai_c = f.read()
        with open(twitter_path, "r", encoding="utf-8") as f:
            twitter_c = f.read()

        # Grok in AI, not Twitter
        self.assertIn("grok.com", ai_c)
        self.assertIn("x.ai", ai_c)
        self.assertNotIn("grok.com", twitter_c)
        self.assertNotIn("x.ai", twitter_c)

        # Twitter in Twitter, not AI
        self.assertIn("twitter.com", twitter_c)
        self.assertIn("x.com", twitter_c)
        self.assertNotIn("DOMAIN-SUFFIX,twitter.com", ai_c)
        self.assertNotIn("DOMAIN-SUFFIX,x.com", ai_c)

        # Muse in AI without broad Meta platforms
        self.assertIn("muse.ai", ai_c)
        self.assertNotIn("facebook.com", ai_c)
        self.assertNotIn("instagram.com", ai_c)
        self.assertNotIn("DOMAIN-SUFFIX,meta.com", ai_c)

    def test_08_upstream_fail_stop_on_single_rule(self):
        """Verify upstream returning abnormally few rules halts build without touching dist/."""
        hashes_before = {}
        for fname in self.lsr_files:
            with open(os.path.join(DIST_DIR, fname), "rb") as f:
                hashes_before[fname] = f.read()

        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.read.return_value = b"# Single rule\nDOMAIN,only-one.com\n"
        mock_resp.__enter__.return_value = mock_resp

        with patch("urllib.request.urlopen", return_value=mock_resp):
            with self.assertRaises(RuntimeError) as ctx:
                build.build_rulesets()
            self.assertIn("abnormally few rules", str(ctx.exception))

        # Verify dist untouched
        for fname in self.lsr_files:
            with open(os.path.join(DIST_DIR, fname), "rb") as f:
                hash_after = f.read()
            self.assertEqual(hashes_before[fname], hash_after)

    def test_09_cross_ruleset_conflict_detection_real_engine(self):
        """Verify real build engine catches exact duplicate rules across rulesets."""
        tmp_dir = tempfile.mkdtemp(prefix="test_conflict_", dir=TEST_TMP_DIR)
        try:
            t_src = os.path.join(tmp_dir, "sources.yml")
            t_dist = os.path.join(tmp_dir, "dist")
            t_a = os.path.join(tmp_dir, "A.list")
            t_b = os.path.join(tmp_dir, "B.list")

            with open(t_a, "w", encoding="utf-8") as f:
                f.write("DOMAIN,dup.example.com\n")
            with open(t_b, "w", encoding="utf-8") as f:
                f.write("DOMAIN,dup.example.com\n")

            with open(t_src, "w", encoding="utf-8") as f:
                f.write(f"""
rulesets:
  ServiceA:
    local_custom: "{t_a.replace(chr(92), '/')}"
  ServiceB:
    local_custom: "{t_b.replace(chr(92), '/')}"
""")
            with self.assertRaises(ValueError) as ctx:
                build.build_rulesets(sources_file=t_src, dist_dir=t_dist)
            self.assertIn("FATAL CONFLICT: Exact rule 'DOMAIN,dup.example.com'", str(ctx.exception))
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    def test_10_illegal_parent_domain_shadowing_real_engine(self):
        """Verify build engine catches un-delegated parent domain shadowing."""
        tmp_dir = tempfile.mkdtemp(prefix="test_shadow_", dir=TEST_TMP_DIR)
        try:
            t_src = os.path.join(tmp_dir, "sources.yml")
            t_dist = os.path.join(tmp_dir, "dist")
            t_child = os.path.join(tmp_dir, "Child.list")
            t_parent = os.path.join(tmp_dir, "Parent.list")

            with open(t_child, "w", encoding="utf-8") as f:
                f.write("DOMAIN,unauthorized.bad.com\n")
            with open(t_parent, "w", encoding="utf-8") as f:
                f.write("DOMAIN-SUFFIX,bad.com\n")

            with open(t_src, "w", encoding="utf-8") as f:
                f.write(f"""
rulesets:
  ChildSet:
    local_custom: "{t_child.replace(chr(92), '/')}"
  ParentSet:
    local_custom: "{t_parent.replace(chr(92), '/')}"
""")
            with self.assertRaises(ValueError) as ctx:
                build.build_rulesets(sources_file=t_src, dist_dir=t_dist)
            self.assertIn("FATAL SHADOWING", str(ctx.exception))
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    def test_11_idempotent_build_no_diff(self):
        """Verify repeated build on deterministic fixture sources results in zero modifications and preserves manifest."""
        test_tmp_root = os.path.join(os.path.dirname(DIST_DIR), ".test_tmp")
        os.makedirs(test_tmp_root, exist_ok=True)
        tmp_dir = tempfile.mkdtemp(prefix="loon_idempotent_", dir=test_tmp_root)
        try:
            t_dist = os.path.join(tmp_dir, "dist")
            t_lock = os.path.join(tmp_dir, "upstream_lock.json")
            t_src = os.path.join(tmp_dir, "sources.yml")
            t_custom = os.path.join(tmp_dir, "custom.list")
            with open(t_custom, "w", encoding="utf-8") as f:
                f.write("DOMAIN-SUFFIX,fixture-local.example.com\nDOMAIN,api.fixture-local.example.com\n")

            fixture_cfg = {
                "metadata": {"max_shrink_ratio": 0.15},
                "rulesets": {
                    "FixtureAlpha": {
                        "output": "FixtureAlpha.lsr",
                        "local_custom": t_custom,
                        "sources": [
                            {
                                "name": "FixtureUpstream",
                                "url": "https://fixture.invalid/upstream.list",
                                "min_rules": 3,
                            }
                        ],
                    }
                },
            }
            with open(t_src, "w", encoding="utf-8") as f:
                yaml.safe_dump(fixture_cfg, f, allow_unicode=True)

            fixture_upstream = (
                b"# Deterministic In-Repo Fixture\n"
                b"DOMAIN,one.fixture.example.org\n"
                b"DOMAIN,two.fixture.example.org\n"
                b"DOMAIN-SUFFIX,three.fixture.example.org\n"
            )

            def controlled_urlopen(req, *args, **kwargs):
                mock_resp = MagicMock()
                mock_resp.status = 200
                mock_resp.read.return_value = fixture_upstream
                mock_resp.__enter__.return_value = mock_resp
                return mock_resp

            with patch("urllib.request.urlopen", side_effect=controlled_urlopen), \
                 patch.object(build, "UPSTREAM_CACHE_DIR", os.path.join(tmp_dir, "cache")), \
                 patch.object(build, "DIST_DIAGNOSTICS_DIR", os.path.join(t_dist, "diagnostics")):
                # 首次构建生成固定基线
                first = build.build_rulesets(
                    sources_file=t_src,
                    dist_dir=t_dist,
                    lock_file=t_lock,
                    allow_new_baseline=True,
                )
                self.assertEqual(first.get("updated_count"), 1)

                lsr_path = os.path.join(t_dist, "FixtureAlpha.lsr")
                manifest_path = os.path.join(t_dist, "diagnostics", "manifest.json")
                with open(lsr_path, "rb") as f:
                    lsr_before = f.read()
                with open(manifest_path, "rb") as f:
                    manifest_before = f.read()

                # 相同固定样本重复构建，必须零差异且不改动 manifest.json
                second = build.build_rulesets(
                    sources_file=t_src,
                    dist_dir=t_dist,
                    lock_file=t_lock,
                    allow_new_baseline=False,
                )
                self.assertEqual(second.get("updated_count"), 0)
                self.assertTrue(second.get("is_zero_change"))

                with open(lsr_path, "rb") as f:
                    lsr_after = f.read()
                with open(manifest_path, "rb") as f:
                    manifest_after = f.read()
                self.assertEqual(lsr_before, lsr_after, "Idempotence violation: FixtureAlpha.lsr changed!")
                self.assertEqual(manifest_before, manifest_after, "Idempotence violation: manifest.json changed on zero changes!")
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    def test_12_diagnostics_manifest_and_plugin_validity(self):
        """Verify diagnostic manifest and plugin files are generated and valid."""
        manifest_path = os.path.join(DIAGNOSTICS_DIST_DIR, "manifest.json")
        lpx_path = os.path.join(DIAGNOSTICS_DIST_DIR, "LoonRules-Diagnostic.lpx")
        js_path = os.path.join(DIAGNOSTICS_DIST_DIR, "loon-rules-diagnostic.js")

        self.assertTrue(os.path.isfile(manifest_path), "manifest.json missing in dist/diagnostics/")
        self.assertTrue(os.path.isfile(lpx_path), "LoonRules-Diagnostic.lpx missing in dist/diagnostics/")
        self.assertTrue(os.path.isfile(js_path), "loon-rules-diagnostic.js missing in dist/diagnostics/")

        with open(manifest_path, "r", encoding="utf-8") as f:
            m = json.load(f)

        self.assertEqual(m.get("schema_version"), "1.0")
        self.assertEqual(len(m.get("rulesets", {})), 19)
        for rname in EXPECTED_RULESETS:
            self.assertIn(rname, m["rulesets"])
            self.assertGreater(m["rulesets"][rname]["total_rules"], 0)
            self.assertTrue(len(m["rulesets"][rname]["sha256"]) == 64)

        # Check physical verification items documented
        self.assertTrue(len(m.get("physical_verification_items", [])) >= 5)

    def test_13_security_scan_no_secrets(self):
        """Verify zero credentials, tokens, private keys, or passwords in repo."""
        from scripts.scan_secrets import scan_tree
        findings = list(scan_tree(BASE_DIR))
        self.assertFalse(findings, f"Security leak detected (file/type only): {findings}")

    def test_14_boundary_01_gemini_vs_google(self):
        """Boundary 1: Gemini vs Ordinary Google. Gemini endpoints in AI-Overseas, broad google in Google."""
        with open(os.path.join(DIST_DIR, "AI-Overseas.lsr"), "r", encoding="utf-8") as f:
            ai_c = f.read()
        with open(os.path.join(DIST_DIR, "Google.lsr"), "r", encoding="utf-8") as f:
            google_c = f.read()

        gemini_endpoints = [
            "gemini.google.com",
            "aistudio.google.com",
            "makersuite.google.com",
            "deepmind.com",
            "generativelanguage.googleapis.com",
            "proactivebackend-pa.googleapis.com",
            "webchannel-robinfrontend-pa.googleapis.com",
            "robinfrontend-pa.googleapis.com",
            "geminiweb-pa.googleapis.com",
            "gemini.gstatic.com",
            "cloudcode-pa.googleapis.com",
        ]
        for ep in gemini_endpoints:
            self.assertIn(ep, ai_c, f"Gemini endpoint '{ep}' missing from AI-Overseas.lsr")
            self.assertNotIn(f"DOMAIN,{ep}", google_c, f"Gemini endpoint '{ep}' must not be claimed by Google.lsr")

        # Broad parent domains prohibited in AI-Overseas
        self.assertNotIn("DOMAIN-SUFFIX,google.com", ai_c)
        self.assertNotIn("DOMAIN-SUFFIX,googleapis.com", ai_c)
        self.assertNotIn("apis.google.com", ai_c)
        self.assertNotIn("DOMAIN-KEYWORD,colab", ai_c)
        self.assertNotIn("DOMAIN-KEYWORD,developerprofiles", ai_c)
        self.assertNotIn("DOMAIN-KEYWORD,generativelanguage", ai_c)

        # Simulation check: gemini.google.com must resolve to AI-Overseas.lsr
        rules_by_file = simulate_hit.load_dist_rules()
        matches = simulate_hit.match_domain("gemini.google.com", rules_by_file)
        self.assertTrue(len(matches) >= 1)
        self.assertEqual(matches[0]["ruleset"], "AI-Overseas.lsr", "gemini.google.com was not matched first by AI-Overseas.lsr")

    def test_15_boundary_02_gemini_vs_drive(self):
        """Boundary 2: Gemini vs Google Drive. Clean separation of storage vs AI."""
        with open(os.path.join(DIST_DIR, "AI-Overseas.lsr"), "r", encoding="utf-8") as f:
            ai_c = f.read()
        with open(os.path.join(DIST_DIR, "GoogleDrive.lsr"), "r", encoding="utf-8") as f:
            drive_c = f.read()

        self.assertIn("drive.google.com", drive_c)
        self.assertIn("docs.google.com", drive_c)
        self.assertNotIn("drive.google.com", ai_c)
        self.assertNotIn("docs.google.com", ai_c)

        self.assertNotIn("gemini.google.com", drive_c)
        self.assertNotIn("aistudio.google.com", drive_c)

        rules_by_file = simulate_hit.load_dist_rules()
        matches = simulate_hit.match_domain("drive.google.com", rules_by_file)
        self.assertEqual(matches[0]["ruleset"], "GoogleDrive.lsr")

    def test_16_boundary_03_drive_vs_shared_api(self):
        """Boundary 3: Google Drive vs Google Shared API (www.googleapis.com). Shared APIs must not be hijacked."""
        with open(os.path.join(DIST_DIR, "AI-Overseas.lsr"), "r", encoding="utf-8") as f:
            ai_c = f.read()
        with open(os.path.join(DIST_DIR, "GoogleDrive.lsr"), "r", encoding="utf-8") as f:
            drive_c = f.read()
        with open(os.path.join(DIST_DIR, "Google.lsr"), "r", encoding="utf-8") as f:
            google_c = f.read()

        # Requirement 7: www.googleapis.com is shared and must NOT be in Drive or AI
        self.assertNotIn("www.googleapis.com", drive_c)
        self.assertNotIn("www.googleapis.com", ai_c)
        self.assertIn("googleapis.com", google_c)

        # Broad googleusercontent.com must not be in GoogleDrive
        self.assertNotIn("DOMAIN-SUFFIX,googleusercontent.com", drive_c)

        rules_by_file = simulate_hit.load_dist_rules()
        matches = simulate_hit.match_domain("www.googleapis.com", rules_by_file)
        self.assertEqual(matches[0]["ruleset"], "Google.lsr")

    def test_17_boundary_04_youtube_vs_google(self):
        """Boundary 4: YouTube vs Ordinary Google. YouTube streaming & CDN isolated from Google."""
        with open(os.path.join(DIST_DIR, "YouTube.lsr"), "r", encoding="utf-8") as f:
            yt_c = f.read()
        with open(os.path.join(DIST_DIR, "Google.lsr"), "r", encoding="utf-8") as f:
            google_c = f.read()
        with open(os.path.join(DIST_DIR, "AI-Overseas.lsr"), "r", encoding="utf-8") as f:
            ai_c = f.read()

        self.assertIn("youtube.com", yt_c)
        self.assertIn("googlevideo.com", yt_c)
        self.assertIn("172.110.32.0/21", yt_c)
        self.assertIn("216.73.80.0/20", yt_c)

        # YouTube CDN IPs excluded from Google.lsr
        self.assertNotIn("172.110.32.0/21", google_c)
        self.assertNotIn("216.73.80.0/20", google_c)

        # deepmind.com in AI, not Google
        self.assertIn("deepmind.com", ai_c)
        self.assertNotIn("deepmind.com", google_c)

        rules_by_file = simulate_hit.load_dist_rules()
        matches = simulate_hit.match_domain("www.youtube.com", rules_by_file)
        self.assertEqual(matches[0]["ruleset"], "YouTube.lsr")

    def test_18_boundary_05_grok_vs_twitter(self):
        """Boundary 5: Grok vs Twitter/X. Grok in AI-Overseas, Twitter in Twitter."""
        with open(os.path.join(DIST_DIR, "AI-Overseas.lsr"), "r", encoding="utf-8") as f:
            ai_c = f.read()
        with open(os.path.join(DIST_DIR, "Twitter.lsr"), "r", encoding="utf-8") as f:
            twitter_c = f.read()

        self.assertIn("grok.com", ai_c)
        self.assertIn("x.ai", ai_c)
        self.assertNotIn("grok.com", twitter_c)
        self.assertNotIn("x.ai", twitter_c)

        self.assertIn("twitter.com", twitter_c)
        self.assertIn("x.com", twitter_c)
        self.assertNotIn("DOMAIN-SUFFIX,twitter.com", ai_c)
        self.assertNotIn("DOMAIN-SUFFIX,x.com", ai_c)

        rules_by_file = simulate_hit.load_dist_rules()
        matches_grok = simulate_hit.match_domain("api.grok.com", rules_by_file)
        self.assertEqual(matches_grok[0]["ruleset"], "AI-Overseas.lsr")

        matches_xai = simulate_hit.match_domain("api.x.ai", rules_by_file)
        self.assertEqual(matches_xai[0]["ruleset"], "AI-Overseas.lsr")

        matches_twitter = simulate_hit.match_domain("api.twitter.com", rules_by_file)
        self.assertEqual(matches_twitter[0]["ruleset"], "Twitter.lsr")

    def test_19_boundary_06_muse_vs_meta(self):
        """Route Muse web and observed app hosts without capturing shared Meta services."""
        rules_by_file = simulate_hit.load_dist_rules()
        ai_ruleset = "AI-Overseas.lsr"
        muse_hosts = ("graph.meta.ai", "hatch-api.meta.ai", "hatch.metaaivm.com")
        for host in ("muse.ai", *muse_hosts):
            with self.subTest(host=host):
                matches = simulate_hit.match_domain(host, rules_by_file)
                self.assertTrue(matches, f"{host} has no matching rule")
                self.assertEqual(matches[0]["ruleset"], ai_ruleset)

        other_meta_hosts = (
            "meta.ai", "api.meta.ai", "metaaivm.com",
            "www.facebook.com", "graph.facebook.com", "www.instagram.com",
            "meta.graph.meta.com", "ar.graph.meta.com", "www.whatsapp.com", "static.fbcdn.net",
        )
        for host in (*other_meta_hosts, *(f"probe.{host}" for host in muse_hosts)):
            with self.subTest(host=host):
                matches = simulate_hit.match_domain(host, rules_by_file)
                self.assertFalse(any(match["ruleset"] == ai_ruleset for match in matches))

    def test_20_boundary_07_testflight_vs_apple_media_vs_apple_direct(self):
        """Boundary 7: TestFlight vs Apple Media vs Apple Direct."""
        with open(os.path.join(DIST_DIR, "TestFlight.lsr"), "r", encoding="utf-8") as f:
            tf_c = f.read()
        with open(os.path.join(DIST_DIR, "Apple-Media.lsr"), "r", encoding="utf-8") as f:
            media_c = f.read()
        with open(os.path.join(DIST_DIR, "Apple-Direct.lsr"), "r", encoding="utf-8") as f:
            direct_c = f.read()

        self.assertIn("testflight.apple.com", tf_c)
        self.assertNotIn("testflight.apple.com", direct_c)
        self.assertNotIn("DOMAIN-SUFFIX,apple.com", tf_c)

        self.assertIn("tv.apple.com", media_c)
        self.assertIn("apple.news", media_c)
        self.assertNotIn("DOMAIN-SUFFIX,apple.com", media_c)

        rules_by_file = simulate_hit.load_dist_rules()
        matches_tf = simulate_hit.match_domain("testflight.apple.com", rules_by_file)
        self.assertEqual(matches_tf[0]["ruleset"], "TestFlight.lsr")

        matches_media = simulate_hit.match_domain("tv.apple.com", rules_by_file)
        self.assertEqual(matches_media[0]["ruleset"], "Apple-Media.lsr")

        matches_direct = simulate_hit.match_domain("icloud.com", rules_by_file)
        self.assertEqual(matches_direct[0]["ruleset"], "Apple-Direct.lsr")

    def test_21_boundary_08_apns_vs_apple_direct(self):
        """Boundary 8: APNs vs Apple Direct. Minimal official APNs isolated from base Apple."""
        with open(os.path.join(DIST_DIR, "Apple-Push.lsr"), "r", encoding="utf-8") as f:
            push_c = f.read()
        with open(os.path.join(DIST_DIR, "Apple-Direct.lsr"), "r", encoding="utf-8") as f:
            direct_c = f.read()

        self.assertIn("push.apple.com", push_c)
        self.assertIn("17.249.0.0/16", push_c)
        self.assertNotIn("17.0.0.0/8", push_c)
        self.assertNotIn("DOMAIN-SUFFIX,apple.com", push_c)

        rules_by_file = simulate_hit.load_dist_rules()
        matches_push = simulate_hit.match_domain("courier.push.apple.com", rules_by_file)
        self.assertEqual(matches_push[0]["ruleset"], "Apple-Push.lsr")

    def test_22_full_pipeline_evaluation_order_simulation(self):
        """Verify simulated top-to-bottom rule evaluation across all 20 services."""
        rules_by_file = simulate_hit.load_dist_rules()
        test_cases = [
            ("push.apple.com", "Apple-Push.lsr"),
            ("chatgpt.com", "AI-Overseas.lsr"),
            ("gemini.google.com", "AI-Overseas.lsr"),
            ("youtube.com", "YouTube.lsr"),
            ("drive.google.com", "GoogleDrive.lsr"),
            ("google.com", "Google.lsr"),
            ("onedrive.live.com", "OneDrive.lsr"),
            ("t.me", "Telegram.lsr"),
            ("twitter.com", "Twitter.lsr"),
            ("discord.com", "Discord.lsr"),
            ("paypal.com", "PayPal.lsr"),
            ("steampowered.com", "Gaming.lsr"),
            ("epicgames.com", "Gaming.lsr"),
            ("github.com", "GitHub.lsr"),
            ("testflight.apple.com", "TestFlight.lsr"),
            ("tv.apple.com", "Apple-Media.lsr"),
            ("deepseek.com", "AI-China-Direct.lsr"),
            ("icloud.com", "Apple-Direct.lsr"),
            ("weixin.com", "China-Direct.lsr"),
            ("douyin.com", "China-Direct.lsr"),
            ("p3-sign.douyinpic.com", "China-Direct.lsr"),
            ("bilibili.com", "China-Direct.lsr"),
        ]
        for domain, expected_ruleset in test_cases:
            matches = simulate_hit.match_domain(domain, rules_by_file)
            self.assertTrue(len(matches) >= 1, f"Domain '{domain}' did not match any rule!")
            self.assertEqual(matches[0]["ruleset"], expected_ruleset,
                             f"Domain '{domain}' matched '{matches[0]['ruleset']}' instead of expected '{expected_ruleset}'")

        # Verify LAN private subnets hit Lan.lsr
        lan_test_cases = [
            ("192.168.1.1", "Lan.lsr"),
            ("10.0.0.1", "Lan.lsr"),
            ("172.16.0.1", "Lan.lsr"),
            ("100.64.0.1", "Lan.lsr"),
        ]
        for ip_addr, expected_ruleset in lan_test_cases:
            matches = simulate_hit.match_target(ip_addr, rules_by_file)
            self.assertTrue(len(matches) >= 1, f"IP '{ip_addr}' did not match any rule!")
            self.assertEqual(matches[0]["ruleset"], expected_ruleset)

    def test_23_upstream_overlap_detection_functionality(self):
        """Verify automated prompt is generated when upstream officially incorporates a custom rule."""
        custom_rules = {"DOMAIN-SUFFIX,1drv.com", "DOMAIN-SUFFIX,custom-new.com"}
        upstream_rules_by_source = {"OneDrive": ["DOMAIN-SUFFIX,1drv.com", "DOMAIN-SUFFIX,onedrive.com"]}
        overlaps = build.detect_upstream_overlaps(custom_rules, upstream_rules_by_source, ruleset_name="OneDrive")

        self.assertEqual(len(overlaps), 1)
        self.assertEqual(overlaps[0]["rule"], "DOMAIN-SUFFIX,1drv.com")
        self.assertEqual(overlaps[0]["ruleset"], "OneDrive")
        self.assertEqual(overlaps[0]["upstream"], "OneDrive")

    def test_24_manifest_mirror_endpoints_structure(self):
        """Verify China-accessible backup mirror and primary mirror endpoints configured in manifest.json."""
        manifest_path = os.path.join(DIAGNOSTICS_DIST_DIR, "manifest.json")
        with open(manifest_path, "r", encoding="utf-8") as f:
            m = json.load(f)

        self.assertIn("primary_base", m)
        self.assertIn("backup_base", m)
        self.assertTrue(m["primary_base"].startswith("https://raw.githubusercontent.com"))
        self.assertTrue(m["backup_base"].startswith("https://fastly.jsdelivr.net"))

        for rname in EXPECTED_RULESETS:
            primary_url = f"{m['primary_base']}/{rname}"
            backup_url = f"{m['backup_base']}/{rname}"
            self.assertTrue(primary_url.endswith(".lsr"))
            self.assertTrue(backup_url.endswith(".lsr"))

    def test_25_sanitize_log_zero_privacy_leak(self):
        """Verify sanitize_log strictly strips credentials, URL paths, tokens, and raw errors."""
        from scripts.sanitize_log import sanitize_har, extract_safe_host, ErrorCategory

        # 1. extract_safe_host test with credentials, port, path, query
        h1 = extract_safe_host("https://admin:super_secret_password123@api.openai.com:8443/v1/chat?token=secret#frag")
        self.assertEqual(h1, "api.openai.com")

        # 2. Synthetic HAR test with sensitive tokens in URL, headers, postData, statusText, and error
        synthetic_har = {
            "log": {
                "entries": [
                    {
                        "startedDateTime": "2026-09-28T12:00:00.000Z",
                        "request": {
                            "url": "https://admin:super_secret_password123@api.openai.com:8443/v1/chat/completions?auth_token=tok_secret_999#frag",
                            "method": "POST",
                            "headers": [
                                {"name": "Authorization", "value": "Bearer sk-secret-bearer-token-12345"},
                                {"name": "Cookie", "value": "session=sess_secret_cookie_abcdef"}
                            ],
                            "postData": {"text": "{\"prompt\": \"confidential private data\"}"},
                            "bodySize": 1024
                        },
                        "response": {
                            "status": 401,
                            "statusText": "Unauthorized user_secret_id_888",
                            "headers": [{"name": "Set-Cookie", "value": "secret_cookie=999"}],
                            "content": {"text": "{\"error\": \"Invalid bearer token\"}", "size": 128},
                            "bodySize": 128
                        },
                        "_error": "Bearer token sk-secret-bearer-token-12345 failed authentication",
                        "_rule": "DOMAIN-SUFFIX,openai.com",
                        "_policy": "AI"
                    },
                    {
                        "startedDateTime": "user@example.com",
                        "request": {
                            "url": "https://api.github.com/zen",
                            "method": "GET"
                        },
                        "response": {"status": 200},
                        "_rule": "Authorization: Bearer SECRETXYZ",
                        "_proxy": "Device-ID-ABC123"
                    }
                ]
            }
        }

        records = sanitize_har(synthetic_har, set(), set())
        self.assertEqual(len(records), 2)
        rec = records[0]
        rec2 = records[1]

        # Check host extracted safely
        self.assertEqual(rec["host"], "api.openai.com")
        self.assertNotIn("url", rec)
        self.assertEqual(rec["status"], 401)
        self.assertEqual(rec["error_category"], ErrorCategory.HTTP_4XX)

        # Check second entry privacy enforcement
        self.assertEqual(rec2["host"], "api.github.com")
        self.assertEqual(rec2["timestamp"], "")   # user@example.com redacted
        self.assertEqual(rec2["rule"], "")        # Authorization: Bearer redacted
        self.assertEqual(rec2["policy"], "PROXY") # Device-ID redacted to safe PROXY

        # Verify zero leakage of credentials, tokens, paths, cookies in serialized output
        all_json = json.dumps(records)
        leaked_secrets = [
            "admin", "super_secret", "password123", "tok_secret", "sk-secret",
            "sess_secret", "user_secret", "/v1/chat/completions", "confidential",
            "SECRETXYZ", "Device-ID-ABC123", "user@example.com", "Authorization"
        ]
        for secret in leaked_secrets:
            self.assertNotIn(secret, all_json, f"Privacy leak detected: '{secret}' found in sanitized record!")

    def test_26_simulate_hit_ip_and_disabled_lcf_rules(self):
        """Verify simulator correctly matches IP-CIDR / IP-CIDR6 and ignores disabled LCF rules."""
        rules_by_file = simulate_hit.load_dist_rules()

        # APNs IPv4 CIDR matching
        m_ip4 = simulate_hit.match_target("17.249.1.5", rules_by_file)
        self.assertTrue(len(m_ip4) >= 1)
        self.assertEqual(m_ip4[0]["ruleset"], "Apple-Push.lsr")

        # APNs IPv6 CIDR matching
        m_ip6 = simulate_hit.match_target("2620:149:a44::1", rules_by_file)
        self.assertTrue(len(m_ip6) >= 1)
        self.assertEqual(m_ip6[0]["ruleset"], "Apple-Push.lsr")

        # LCF simulation skipping enabled=false
        mock_lcf = os.path.join(TEST_TMP_DIR, "mock.lcf")
        with open(mock_lcf, "w", encoding="utf-8") as f:
            f.write("""[Rule]
DOMAIN,disabled-rule.com,DIRECT,enabled=false
DOMAIN,enabled-rule.com,DIRECT

[Remote Rule]
https://raw.githubusercontent.com/.../dist/Disabled.lsr, policy=DIRECT, tag=Disabled, enabled=false
https://raw.githubusercontent.com/.../dist/Apple-Push.lsr, policy=DIRECT, tag=Apple-Push
""")
        pipe = simulate_hit.load_lcf_pipeline(mock_lcf)
        self.assertIsNotNone(pipe)
        local_values = [r["value"] for r in pipe["local_rules"]]
        self.assertIn("enabled-rule.com", local_values)
        self.assertNotIn("disabled-rule.com", local_values)
        self.assertIn("Apple-Push.lsr", pipe["remote_order"])
        self.assertNotIn("Disabled.lsr", pipe["remote_order"])

    def test_27_sanitize_unknown_rule_and_policy_labels(self):
        """Verify unknown rule labels and private policy/node names are strictly redacted."""
        from scripts.sanitize_log import sanitize_safe_rule_label, sanitize_safe_policy_label

        # Unknown rule labels stripped
        self.assertEqual(sanitize_safe_rule_label("MyPrivateRule"), "")
        self.assertEqual(sanitize_safe_rule_label("CustomSecretTag"), "")
        self.assertEqual(sanitize_safe_rule_label("MyNode123"), "")

        # Known public rulesets allowed
        self.assertEqual(sanitize_safe_rule_label("AI-Overseas.lsr"), "AI-Overseas.lsr")
        self.assertEqual(sanitize_safe_rule_label("GoogleDrive"), "GoogleDrive")

        # Unknown policies/nodes sanitized to PROXY
        self.assertEqual(sanitize_safe_policy_label("PrivateNode123"), "PROXY")
        self.assertEqual(sanitize_safe_policy_label("HK-BGP-01"), "PROXY")
        self.assertEqual(sanitize_safe_policy_label("MyCustomProxyGroup"), "PROXY")

        # Safe built-in and category policies preserved
        self.assertEqual(sanitize_safe_policy_label("DIRECT"), "DIRECT")
        self.assertEqual(sanitize_safe_policy_label("REJECT"), "REJECT")
        self.assertEqual(sanitize_safe_policy_label("Apple Push"), "Apple Push")

        # simulate_hit FINAL policy sanitization
        mock_lcf = os.path.join(TEST_TMP_DIR, "mock_final.lcf")
        with open(mock_lcf, "w", encoding="utf-8") as f:
            f.write("[Rule]\nFINAL,PrivateNode123\n")
        pipe = simulate_hit.load_lcf_pipeline(mock_lcf)
        self.assertEqual(pipe["final_policy"], "PrivateNode123")

        # Redirect stdout and assert simulate prints sanitized FINAL,PROXY
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            simulate_hit.simulate("nonexistent-unmatched-domain-12345.xyz", [], local_rules=[], lcf_meta=pipe)
        out = buf.getvalue()
        self.assertIn("FINAL,PROXY", out)
        self.assertNotIn("PrivateNode123", out)

    def test_28_upstream_failure_injection(self):
        """Verify HTTP 404/500 and network drop fail strictly and do not use cache without --offline."""
        import urllib.error
        from unittest.mock import patch

        # 1. HTTP 404 fail-stop
        with patch("urllib.request.urlopen") as mock_open:
            mock_open.side_effect = urllib.error.HTTPError(
                "https://raw.githubusercontent.com/.../404.list", 404, "Not Found", {}, None
            )
            with self.assertRaises(RuntimeError) as cm:
                build.fetch_upstream_strict("https://example.com/404.list", allow_offline_cache=False)
            self.assertIn("HTTP 404", str(cm.exception))

        # 2. HTTP 500 fail-stop
        with patch("urllib.request.urlopen") as mock_open:
            mock_open.side_effect = urllib.error.HTTPError(
                "https://raw.githubusercontent.com/.../500.list", 500, "Internal Server Error", {}, None
            )
            with self.assertRaises(RuntimeError) as cm:
                build.fetch_upstream_strict("https://example.com/500.list", allow_offline_cache=False)
            self.assertIn("HTTP 500", str(cm.exception))

        # 3. Network offline fail-stop when allow_offline_cache=False
        with patch("urllib.request.urlopen") as mock_open:
            mock_open.side_effect = urllib.error.URLError("Network is unreachable")
            with self.assertRaises(RuntimeError) as cm:
                build.fetch_upstream_strict("https://example.com/offline.list", allow_offline_cache=False)
            self.assertIn("Failed to fetch upstream rule", str(cm.exception))

    def test_29_atomic_directory_switch_and_rollback(self):
        """Verify switch_dist_directory in-flight rollback and recover_interrupted_dist crash recovery."""
        test_dist = os.path.join(TEST_TMP_DIR, "test_dist_actual")
        os.makedirs(test_dist, exist_ok=True)
        orig_file = os.path.join(test_dist, "original.lsr")
        with open(orig_file, "w", encoding="utf-8") as f:
            f.write("# ORIGINAL CONTENT\n")

        test_new = os.path.join(TEST_TMP_DIR, "test_dist_new_actual")
        os.makedirs(test_new, exist_ok=True)
        new_file = os.path.join(test_new, "new.lsr")
        with open(new_file, "w", encoding="utf-8") as f:
            f.write("# NEW CONTENT\n")

        # 1. Test in-flight rollback in switch_dist_directory when second rename fails
        real_rename = os.rename
        rename_call_count = [0]
        def faulty_rename(src, dst):
            rename_call_count[0] += 1
            if rename_call_count[0] == 2:  # Step 2: dist_new -> dist
                raise OSError("Injected disk I/O error during second rename")
            return real_rename(src, dst)

        with patch("os.rename", side_effect=faulty_rename):
            with self.assertRaises(RuntimeError) as cm:
                build.switch_dist_directory(test_new, test_dist)
            self.assertIn("Directory switch failed, previous dist restored", str(cm.exception))

        # Assert rollback preserved original content
        self.assertTrue(os.path.isdir(test_dist))
        self.assertTrue(os.path.isfile(orig_file))
        with open(orig_file, "r", encoding="utf-8") as f:
            self.assertEqual(f.read(), "# ORIGINAL CONTENT\n")

        # 2. Test crash recovery: simulate process terminated mid-switch (dist missing, .dist_old exists)
        dist_parent = os.path.dirname(os.path.abspath(test_dist))
        dist_old = os.path.join(dist_parent, ".dist_old")
        if os.path.exists(dist_old):
            shutil.rmtree(dist_old, ignore_errors=True)
        os.rename(test_dist, dist_old)
        self.assertFalse(os.path.exists(test_dist))
        self.assertTrue(os.path.exists(dist_old))

        # Call recover_interrupted_dist
        recovered = build.recover_interrupted_dist(test_dist)
        self.assertTrue(recovered)
        self.assertTrue(os.path.isdir(test_dist))
        self.assertTrue(os.path.isfile(orig_file))
        self.assertFalse(os.path.exists(dist_old))

        # Verify manifest.json does NOT contain release_commit
        manifest_path = os.path.join(DIAGNOSTICS_DIST_DIR, "manifest.json")
        with open(manifest_path, "r", encoding="utf-8") as f:
            m = json.load(f)
        self.assertNotIn("release_commit", m)
        self.assertIn("content_revision", m)

    def test_30_custom_zero_overlap_with_upstream(self):
        """Verify rules/custom/*.list has zero duplicates with upstream."""
        cfg = build.load_sources(SOURCES_FILE)
        all_overlaps = []
        for name, rcfg in cfg.get("rulesets", {}).items():
            custom_field = rcfg.get("local_custom", "")
            custom_files_rel = [custom_field] if isinstance(custom_field, str) else (custom_field or [])
            c_rules = set()
            for custom_file_rel in custom_files_rel:
                if not custom_file_rel:
                    continue
                custom_file = os.path.join(BASE_DIR, custom_file_rel)
                if not os.path.isfile(custom_file):
                    continue
                with open(custom_file, "r", encoding="utf-8") as f:
                    for line in f:
                        cl = build.clean_rule_line(line)
                        if cl and not cl.startswith("INVALID_SYNTAX:"):
                            c_rules.add(cl)
            for src in rcfg.get("sources", []):
                surl = src.get("url")
                cache_path = build.get_upstream_cache_path(surl)
                if os.path.isfile(cache_path):
                    with open(cache_path, "r", encoding="utf-8") as f:
                        up_text = f.read()
                    up_rules = [build.clean_rule_line(l) for l in up_text.splitlines() if build.clean_rule_line(l)]
                    ovs = build.detect_upstream_overlaps(c_rules, {src.get("name"): up_rules}, ruleset_name=name)
                    all_overlaps.extend(ovs)

        self.assertEqual(len(all_overlaps), 0, f"Expected zero custom duplicates with upstream, found: {all_overlaps}")

    def test_31_googleusercontent_placement_boundary(self):
        """Verify DOMAIN-SUFFIX,googleusercontent.com is in Google.lsr and absent in AI and Drive."""
        google_path = os.path.join(DIST_DIR, "Google.lsr")
        ai_path = os.path.join(DIST_DIR, "AI-Overseas.lsr")
        drive_path = os.path.join(DIST_DIR, "GoogleDrive.lsr")

        with open(google_path, "r", encoding="utf-8") as f:
            g_c = f.read()
        with open(ai_path, "r", encoding="utf-8") as f:
            ai_c = f.read()
        with open(drive_path, "r", encoding="utf-8") as f:
            dr_c = f.read()

        self.assertIn("DOMAIN-SUFFIX,googleusercontent.com", g_c, "googleusercontent.com missing in Google.lsr!")
        self.assertNotIn("googleusercontent.com", ai_c, "googleusercontent.com leaked into AI-Overseas.lsr!")
        self.assertNotIn("googleusercontent.com", dr_c, "googleusercontent.com leaked into GoogleDrive.lsr!")

        # Verify total rules across all 19 .lsr files matches manifest declarations
        manifest_path = os.path.join(DIST_DIR, "diagnostics", "manifest.json")
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest_data = json.load(f)
        manifest_total = sum(r.get("total_rules", 0) for r in manifest_data.get("rulesets", {}).values())
        total_rules = 0
        for fname in self.lsr_files:
            total_rules += build.count_lsr_rules(os.path.join(DIST_DIR, fname))
        self.assertEqual(total_rules, manifest_total, f"Ruleset total {total_rules} does not match manifest {manifest_total}")
        self.assertGreaterEqual(total_rules, 21158, f"Total rules regressed below baseline 21158: {total_rules}")

    def test_32_public_19_order_fixture_and_four_stage_pipeline(self):
        """Verify complete 4-stage pipeline against public 19-class order fixture."""
        fixture_path = os.path.join(BASE_DIR, "tests", "fixtures", "sample_order_19.fixture")
        if not os.path.isfile(fixture_path):
            fixture_path = os.path.join(BASE_DIR, "tests", "fixtures", "sample_order_20.fixture")
        self.assertTrue(os.path.isfile(fixture_path), "sample_order_19.fixture missing!")

        pipeline = simulate_hit.load_lcf_pipeline(fixture_path)
        self.assertIsNotNone(pipeline)
        self.assertEqual(len(pipeline["remote_order"]), 19, "Expected 19 rulesets in remote_order")

        rules_by_file = simulate_hit.load_dist_rules(pipeline["remote_order"])
        local_rules = pipeline["local_rules"]
        simulated_plugin_rules = [
            {"type": "DOMAIN", "value": "plugin-injected.example.com", "raw": "DOMAIN,plugin-injected.example.com"}
        ]

        # Stage 1: Local [Rule] outranks everything
        m_s1 = simulate_hit.match_target("local-override.example.com", rules_by_file, local_rules=local_rules)
        self.assertEqual(m_s1[0]["stage"], "Stage 1 (Local [Rule])")

        # Stage 2: Plugin [Rule] outranks Stage 3
        m_s2 = simulate_hit.match_target("plugin-injected.example.com", rules_by_file, local_rules=local_rules, plugin_rules=simulated_plugin_rules)
        self.assertEqual(m_s2[0]["stage"], "Stage 2 (Plugin [Rule])")

        # Stage 3: Specific before broad evaluations (First Match Wins)
        # CRITICAL: YouTube specific Google subdomain must hit YouTube.lsr, NOT Google.lsr
        m_yt_sub = simulate_hit.match_target("youtube-ui.l.google.com", rules_by_file, local_rules=local_rules)
        self.assertEqual(m_yt_sub[0]["ruleset"], "YouTube.lsr", "youtube-ui.l.google.com must hit YouTube.lsr before Google.lsr!")

        m_yt = simulate_hit.match_target("www.youtube.com", rules_by_file, local_rules=local_rules)
        self.assertEqual(m_yt[0]["ruleset"], "YouTube.lsr")

        m_gd = simulate_hit.match_target("drive.google.com", rules_by_file, local_rules=local_rules)
        self.assertEqual(m_gd[0]["ruleset"], "GoogleDrive.lsr", "drive.google.com must hit GoogleDrive.lsr before Google.lsr!")

        m_g = simulate_hit.match_target("google.com", rules_by_file, local_rules=local_rules)
        self.assertEqual(m_g[0]["ruleset"], "Google.lsr")

        # Gaming platform evaluations
        m_steam = simulate_hit.match_target("steampowered.com", rules_by_file, local_rules=local_rules)
        self.assertEqual(m_steam[0]["ruleset"], "Gaming.lsr")

        m_epic = simulate_hit.match_target("epicgames.com", rules_by_file, local_rules=local_rules)
        self.assertEqual(m_epic[0]["ruleset"], "Gaming.lsr")

        # Apple services boundaries
        m_tf = simulate_hit.match_target("testflight.apple.com", rules_by_file, local_rules=local_rules)
        self.assertEqual(m_tf[0]["ruleset"], "TestFlight.lsr")

        m_media = simulate_hit.match_target("tv.apple.com", rules_by_file, local_rules=local_rules)
        self.assertEqual(m_media[0]["ruleset"], "Apple-Media.lsr")

        m_apple_dir = simulate_hit.match_target("icloud.com", rules_by_file, local_rules=local_rules)
        self.assertEqual(m_apple_dir[0]["ruleset"], "Apple-Direct.lsr")

        m_push = simulate_hit.match_target("push.apple.com", rules_by_file, local_rules=local_rules)
        self.assertEqual(m_push[0]["ruleset"], "Apple-Push.lsr")

        # LAN before China-GeoIP priority
        m_lan = simulate_hit.match_target("192.168.1.1", rules_by_file, local_rules=local_rules)
        self.assertEqual(m_lan[0]["ruleset"], "Lan.lsr")

        m_cgnat = simulate_hit.match_target("100.64.1.1", rules_by_file, local_rules=local_rules)
        self.assertEqual(m_cgnat[0]["ruleset"], "Lan.lsr")

        # Mainland China incident IP and IPv6 hit China-GeoIP
        m_incident = simulate_hit.match_target("119.147.195.212", rules_by_file, local_rules=local_rules)
        self.assertTrue(len(m_incident) >= 1, "Douyin incident IP 119.147.195.212 must hit China-GeoIP, not fall through to FINAL!")
        self.assertEqual(m_incident[0]["ruleset"], "China-GeoIP.lsr")

        m_v6 = simulate_hit.match_target("240e:97c:2f:1::1", rules_by_file, local_rules=local_rules)
        self.assertTrue(len(m_v6) >= 1, "China Telecom IPv6 sample must hit China-GeoIP.lsr!")
        self.assertEqual(m_v6[0]["ruleset"], "China-GeoIP.lsr")

        # Stage 4: Unmatched targets fall through to FINAL
        m_unmatched = simulate_hit.match_target("completely-unmatched-unknown-service.xyz", rules_by_file, local_rules=local_rules)
        self.assertEqual(len(m_unmatched), 0, "Unmatched domain must have 0 stage 1-3 hits to trigger FINAL")

        m_foreign_ip = simulate_hit.match_target("1.1.1.1", rules_by_file, local_rules=local_rules)
        self.assertEqual(len(m_foreign_ip), 0, "Foreign IP 1.1.1.1 must not match China-GeoIP and fall through to FINAL")

    def test_33_paypal_curation_regression(self):
        """Verify PayPal curated operational domains are present and scam/phishing domains are excluded."""
        paypal_path = os.path.join(DIST_DIR, "PayPal.lsr")
        with open(paypal_path, "r", encoding="utf-8") as f:
            pp_content = f.read()

        official_domains = [
            "paypal.com", "paypalobjects.com", "paypal.me", "braintreegateway.com",
            "braintreepayments.com", "venmo.com", "xoom.com", "simility.com",
            "paydiant.com", "anfutong.cn", "beibao.cn", "beibao.com.cn"
        ]
        for d in official_domains:
            self.assertIn(d, pp_content, f"Official PayPal domain '{d}' missing from PayPal.lsr!")

        phishing_domains = [
            "pa9pal.com", "account-paypal.info", "accountpaypal.com",
            "login-paypal.com", "filipino-music.net", "i-o-u.info"
        ]
        for p in phishing_domains:
            self.assertNotIn(p, pp_content, f"Phishing/typosquatting domain '{p}' leaked into PayPal.lsr!")

    def test_34_gaming_platform_purged_domains_regression(self):
        """Verify Gaming platform domains (Steam and Epic) are present and non-platform/piracy domains are excluded."""
        gaming_path = os.path.join(DIST_DIR, "Gaming.lsr")
        self.assertTrue(os.path.isfile(gaming_path), "Gaming.lsr missing in dist!")
        with open(gaming_path, "r", encoding="utf-8") as f:
            gaming_content = f.read()

        # Steam platform domains present
        self.assertIn("steampowered.com", gaming_content)
        self.assertIn("steamcommunity.com", gaming_content)
        self.assertIn("steamgames.com", gaming_content)

        # Epic platform domains present
        self.assertIn("epicgames.com", gaming_content)
        self.assertIn("unrealengine.com", gaming_content)

        # Third-party piracy, unbundled stores, and shared customer support SDKs purged
        for p in ["steamunlocked.net", "humblebundle.com", "fanatical.com", "helpshift.com"]:
            self.assertNotIn(p, gaming_content, f"Purged domain '{p}' leaked into Gaming.lsr!")

    def test_35_manifest_offline_integrity_and_mirror_contract(self):
        """Verify manifest.json contains all 19 rulesets with valid SHA256 hashes offline."""
        manifest_path = os.path.join(DIST_DIR, "diagnostics", "manifest.json")
        with open(manifest_path, "r", encoding="utf-8") as f:
            man = json.load(f)

        rulesets = man.get("rulesets", {})
        self.assertEqual(len(rulesets), 19, f"Expected 19 rulesets in manifest, found {len(rulesets)}")

        for rname, meta in rulesets.items():
            lsr_path = os.path.join(DIST_DIR, rname)
            self.assertTrue(os.path.isfile(lsr_path), f"Ruleset file '{rname}' in manifest missing on disk!")
            with open(lsr_path, "r", encoding="utf-8") as f:
                lines = [l.strip() for l in f if l.strip() and not l.startswith("#") and not l.startswith(";")]
            rule_body = "\n".join(lines)
            computed_hash = hashlib.sha256(rule_body.encode("utf-8")).hexdigest()
            self.assertEqual(meta["sha256"], computed_hash, f"SHA256 mismatch for ruleset '{rname}'!")
            self.assertGreater(meta["total_rules"], 0)

    def test_36_douyin_incident_regression(self):
        """Verify Douyin image, CDN, video, and API domains match China-Direct and incident IP hits China-GeoIP."""
        rules_by_file = simulate_hit.load_dist_rules()

        douyin_incident_domains = [
            "p3-sign.douyinpic.com",
            "p6-sign.douyinpic.com",
            "p9-sign.douyinpic.com",
            "v26-web.douyinvod.com",
            "sf3-cdn-tos.douyinstatic.com",
            "lf3-static.bytednsdoc.com",
            "v5-dy-o-abtest.zjcdn.com",
            "douyincdn.com",
            "douyinpic.com",
            "douyin.com",
            "snssdk.com",
            "bytedance.com",
            "byteimg.com",
            "bytedns.net",
            "zijieapi.com",
            "ibytedtos.com",
            "bilibili.com",
            "bilivideo.com"
        ]

        for domain in douyin_incident_domains:
            matches = simulate_hit.match_domain(domain, rules_by_file)
            self.assertTrue(len(matches) >= 1, f"Douyin domain '{domain}' did not match any rule and fell into FINAL!")
            self.assertEqual(matches[0]["ruleset"], "China-Direct.lsr",
                             f"Douyin domain '{domain}' matched '{matches[0]['ruleset']}' instead of 'China-Direct.lsr'")

        # Incident IP 119.147.195.212 regression: must match China-GeoIP.lsr via 119.144.0.0/14
        ip_matches = simulate_hit.match_target("119.147.195.212", rules_by_file)
        self.assertTrue(len(ip_matches) >= 1, "Douyin incident IP 119.147.195.212 fell into FINAL!")
        self.assertEqual(ip_matches[0]["ruleset"], "China-GeoIP.lsr")

    def test_37_ip_cidr_syntax_and_containment(self):
        """Verify all IP-CIDR and IP-CIDR6 rules in all rulesets have strictly valid syntax, masks, and order."""
        for fname in self.lsr_files:
            fpath = os.path.join(DIST_DIR, fname)
            with open(fpath, "r", encoding="utf-8") as f:
                for line_idx, line in enumerate(f, 1):
                    clean = line.strip()
                    if not clean or clean.startswith("#") or clean.startswith(";"):
                        continue
                    parts = clean.split(",")
                    rtype = parts[0].strip()
                    if rtype in ("IP-CIDR", "IP-CIDR6"):
                        cidr = parts[1].strip()
                        # Strict validation: no host bits allowed, valid subnet notation
                        try:
                            net = ipaddress.ip_network(cidr, strict=True)
                        except ValueError as e:
                            self.fail(f"Invalid {rtype} rule '{clean}' in {fname}:{line_idx}: {e}")

                        if rtype == "IP-CIDR":
                            self.assertEqual(net.version, 4, f"IP-CIDR rule '{clean}' in {fname} is not IPv4!")
                            self.assertTrue(0 <= net.prefixlen <= 32)
                        elif rtype == "IP-CIDR6":
                            self.assertEqual(net.version, 6, f"IP-CIDR6 rule '{clean}' in {fname} is not IPv6!")
                            self.assertTrue(0 <= net.prefixlen <= 128)

        # Verify containment priority: Lan matches before China-GeoIP
        rules_by_file = simulate_hit.load_dist_rules()
        m_lan = simulate_hit.match_target("10.1.2.3", rules_by_file)
        self.assertEqual(m_lan[0]["ruleset"], "Lan.lsr")
        m_cgnat = simulate_hit.match_target("100.64.1.1", rules_by_file)
        self.assertEqual(m_cgnat[0]["ruleset"], "Lan.lsr")

        # Verify Apple Push containment
        m_push = simulate_hit.match_target("17.249.0.5", rules_by_file)
        self.assertEqual(m_push[0]["ruleset"], "Apple-Push.lsr")

        # Verify Telegram containment
        m_tg = simulate_hit.match_target("91.108.4.1", rules_by_file)
        self.assertEqual(m_tg[0]["ruleset"], "Telegram.lsr")

        # Verify Douyin incident IP containment
        m_douyin_ip = simulate_hit.match_target("119.147.195.212", rules_by_file)
        self.assertEqual(m_douyin_ip[0]["ruleset"], "China-GeoIP.lsr")

        # Verify China IPv6 containment
        m_v6 = simulate_hit.match_target("240e:97c:2f:1::1", rules_by_file)
        self.assertEqual(m_v6[0]["ruleset"], "China-GeoIP.lsr")

    def test_38_coverage_and_machine_contract(self):
        """Verify strict machine contract across sources.yml, upstream_lock.json, and dist/*.lsr."""
        sources_path = os.path.join(BASE_DIR, "sources.yml")
        with open(sources_path, "r", encoding="utf-8") as f:
            sources_data = yaml.safe_load(f)

        rulesets = sources_data.get("rulesets", {})
        self.assertEqual(len(rulesets), 19, f"Expected 19 rulesets declared in sources.yml, found {len(rulesets)}")

        with open(build.UPSTREAM_LOCK_FILE, "r", encoding="utf-8") as f:
            lock_data = json.load(f)

        # Mandatory upstream mapping contract: assert each service has its essential upstream configured
        mandatory_upstreams = {
            "AI-Overseas": ["OpenAI", "Claude", "Gemini"],
            "YouTube": ["YouTube"],
            "GoogleDrive": ["GoogleDrive"],
            "Google": ["Google"],
            "OneDrive": ["OneDrive"],
            "Telegram": ["Telegram"],
            "Twitter": ["Twitter"],
            "Discord": ["Discord"],
            "Gaming": ["Steam", "Epic"],
            "GitHub": ["GitHub"],
            "TestFlight": ["TestFlight"],
            "Apple-Media": ["AppleTV", "AppleNews"],
            "Apple-Direct": ["AppleMusic", "iCloud", "SystemOTA"],
            "China-Direct": ["WeChat", "Alibaba", "JingDong", "DouYin", "BiliBili"],
            "China-GeoIP": ["ChinaIPs"]
        }

        for rname, expected_srcs in mandatory_upstreams.items():
            self.assertIn(rname, rulesets, f"Mandatory ruleset '{rname}' missing in sources.yml!")
            configured_srcs = [s["name"] for s in rulesets[rname].get("sources", [])]
            for es in expected_srcs:
                self.assertIn(es, configured_srcs, f"Mandatory upstream '{es}' missing from ruleset '{rname}' in sources.yml!")

        # Semantic domain/IP existence contract in generated .lsr files
        semantic_checks = {
            "AI-Overseas.lsr": ["chatgpt.com", "claude.ai", "gemini.google.com"],
            "YouTube.lsr": ["youtube.com", "googlevideo.com", "youtube-ui.l.google.com"],
            "GoogleDrive.lsr": ["drive.google.com"],
            "Google.lsr": ["google.com", "googleusercontent.com"],
            "Telegram.lsr": ["t.me", "91.108.4.0/22"],
            "Twitter.lsr": ["twitter.com", "x.com"],
            "Discord.lsr": ["discord.com"],
            "PayPal.lsr": ["paypal.com", "braintreegateway.com"],
            "Gaming.lsr": ["steampowered.com", "epicgames.com"],
            "GitHub.lsr": ["github.com"],
            "TestFlight.lsr": ["testflight.apple.com"],
            "Apple-Media.lsr": ["tv.apple.com", "apple.news"],
            "Apple-Push.lsr": ["push.apple.com", "17.249.0.0/16"],
            "Apple-Direct.lsr": ["icloud.com", "music.apple.com", "gsa.apple.com", "idmsa.apple.com", "guzzoni.apple.com", "mesu.apple.com"],
            "AI-China-Direct.lsr": ["deepseek.com", "kimi.ai"],
            "China-Direct.lsr": ["weixin.qq.com", "taobao.com", "jd.com", "douyin.com", "douyinpic.com", "bilibili.com"],
            "Lan.lsr": ["10.0.0.0/8", "192.168.0.0/16", "172.16.0.0/12"],
            "China-GeoIP.lsr": ["GEOIP,CN", "119.144.0.0/14"]
        }

        for fname, expected_entries in semantic_checks.items():
            fpath = os.path.join(DIST_DIR, fname)
            with open(fpath, "r", encoding="utf-8") as fh:
                f_text = fh.read()
            for entry in expected_entries:
                self.assertIn(entry, f_text, f"Semantic check failed: '{entry}' missing in {fname}!")

        # Verify excluded domains are strictly absent
        exclusions_check = {
            "AI-Overseas.lsr": ["stripe.com", "auth0.com", "sentry.io"],
            "GoogleDrive.lsr": ["www.googleapis.com"],
            "Twitter.lsr": ["grok.com"],
            "Gaming.lsr": ["steamunlocked.net", "helpshift.com"]
        }
        for fname, forbidden_entries in exclusions_check.items():
            fpath = os.path.join(DIST_DIR, fname)
            with open(fpath, "r", encoding="utf-8") as fh:
                f_text = fh.read()
            for f_entry in forbidden_entries:
                self.assertNotIn(f_entry, f_text, f"Exclusion check failed: '{f_entry}' found in {fname}!")

        # Verify policy neutrality across all 19 rulesets
        forbidden_policy_tokens = [",PROXY", ",DIRECT", ",REJECT", ",US", ",HK", ",JP", ",Final", ",All"]
        for rname in rulesets.keys():
            lsr_file = f"{rname}.lsr"
            lsr_path = os.path.join(DIST_DIR, lsr_file)
            self.assertTrue(os.path.isfile(lsr_path), f"Missing .lsr file for ruleset '{rname}'")

            with open(lsr_path, "r", encoding="utf-8") as f:
                content = f.read()
                for token in forbidden_policy_tokens:
                    self.assertNotIn(token, content, f"Policy token '{token}' leaked into {lsr_file}!")

    def test_39_missing_custom_file_does_not_skip_upstream(self):
        """Verify that a ruleset lacking a local_custom file still ingests its upstream sources."""
        test_sources = {
            "metadata": {"max_shrink_ratio": 0.5},
            "rulesets": {
                "MockSet": {
                    "description": "Mock ruleset without local custom file",
                    "sources": [
                        {
                            "name": "MockUpstream",
                            "url": "https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Loon/Claude/Claude.list",
                            "min_rules": 1
                        }
                    ]
                    # Note: NO local_custom declared here!
                }
            }
        }
        tmp_sources_file = os.path.join(TEST_TMP_DIR, "sources_no_custom.yml")
        with open(tmp_sources_file, "w", encoding="utf-8") as f:
            yaml.dump(test_sources, f)

        tmp_dist = os.path.join(TEST_TMP_DIR, "dist_no_custom")
        os.makedirs(tmp_dist, exist_ok=True)
        tmp_lock = os.path.join(TEST_TMP_DIR, "lock_no_custom.json")

        # Build with offline cache enabled
        build.build_rulesets(
            sources_file=tmp_sources_file,
            dist_dir=tmp_dist,
            lock_file=tmp_lock,
            allow_new_baseline=True,
            offline=True
        )

        mock_lsr = os.path.join(tmp_dist, "MockSet.lsr")
        self.assertTrue(os.path.isfile(mock_lsr), "MockSet.lsr was not created!")
        rule_cnt = build.count_lsr_rules(mock_lsr)
        self.assertGreater(rule_cnt, 0, "Upstream rules were not ingested when local_custom is absent!")

    def test_40_verify_mirrors_fault_injection(self):
        """Verify scripts/verify_mirrors.py fail-stop and exit code under 5 fault-injection scenarios."""
        import verify_mirrors

        class MockResponse:
            def __init__(self, data, status=200):
                self._data = data if isinstance(data, bytes) else data.encode("utf-8")
                self.status = status

            def read(self):
                return self._data

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc_val, exc_tb):
                pass

        # 1. Fault injection: Both mirrors down (raises exception)
        def mock_both_down(req, **kwargs):
            raise urllib.error.URLError("Connection refused")

        res_both_down = verify_mirrors.verify_mirrors(exit_on_failure=False, urlopen_fn=mock_both_down)
        self.assertFalse(res_both_down, "verify_mirrors must fail when both mirrors are down!")

        # 2. Fault injection: Primary down, backup returns 404
        def mock_single_down(req, **kwargs):
            url = req.full_url if hasattr(req, "full_url") else str(req)
            if "raw.githubusercontent.com" in url:
                raise urllib.error.URLError("Host down")
            return MockResponse("", status=404)

        res_single_down = verify_mirrors.verify_mirrors(exit_on_failure=False, urlopen_fn=mock_single_down)
        self.assertFalse(res_single_down, "verify_mirrors must fail when a mirror is down or 404!")

        # 3. Fault injection: Remote manifest missing rulesets
        bad_manifest = json.dumps({"schema_version": "1.0", "rulesets": {}}).encode("utf-8")
        def mock_bad_manifest(req, **kwargs):
            return MockResponse(bad_manifest, status=200)

        res_bad_man = verify_mirrors.verify_mirrors(exit_on_failure=False, urlopen_fn=mock_bad_manifest)
        self.assertFalse(res_bad_man, "verify_mirrors must fail when manifest ruleset count is invalid!")

        # 4. Fault injection: Ruleset content corrupted (SHA256 mismatch)
        manifest_path = os.path.join(DIST_DIR, "diagnostics", "manifest.json")
        with open(manifest_path, "r", encoding="utf-8") as f:
            valid_manifest_bytes = f.read().encode("utf-8")

        def mock_corrupted_file(req, **kwargs):
            url = req.full_url if hasattr(req, "full_url") else str(req)
            if "manifest.json" in url:
                return MockResponse(valid_manifest_bytes, status=200)
            return MockResponse("CORRUPTED_RULE_CONTENT\nDOMAIN,corrupt.example.com\n", status=200)

        res_corrupt = verify_mirrors.verify_mirrors(exit_on_failure=False, urlopen_fn=mock_corrupted_file)
        self.assertFalse(res_corrupt, "verify_mirrors must fail when SHA256 does not match!")

        # 5. Fault injection: Diagnostic script or LPX tampered (bad content / SHA mismatch)
        def mock_tampered_diag(req, **kwargs):
            url = req.full_url if hasattr(req, "full_url") else str(req)
            if "manifest.json" in url:
                return MockResponse(valid_manifest_bytes, status=200)
            if "loon-rules-diagnostic.js" in url or "LoonRules-Diagnostic.lpx" in url:
                return MockResponse("TAMPERED_DIAGNOSTIC_CONTENT\nconsole.log('malicious');\n", status=200)
            fname = url.split("/")[-1]
            local_path = os.path.join(DIST_DIR, fname)
            if os.path.isfile(local_path):
                with open(local_path, "rb") as fh:
                    return MockResponse(fh.read(), status=200)
            return MockResponse("", status=404)

        res_tampered_diag = verify_mirrors.verify_mirrors(exit_on_failure=False, urlopen_fn=mock_tampered_diag)
        self.assertFalse(res_tampered_diag, "verify_mirrors must fail when diagnostic JS/LPX is tampered!")

        # 6. Fault injection: Remote manifest ruleset metadata tampered (single ruleset SHA256 altered to zeros)
        tampered_man_dict = json.loads(valid_manifest_bytes.decode("utf-8"))
        if "YouTube.lsr" in tampered_man_dict.get("rulesets", {}):
            tampered_man_dict["rulesets"]["YouTube.lsr"]["sha256"] = "0" * 64
        tampered_man_bytes = json.dumps(tampered_man_dict).encode("utf-8")

        def mock_tampered_manifest_ruleset(req, **kwargs):
            url = req.full_url if hasattr(req, "full_url") else str(req)
            if "manifest.json" in url:
                return MockResponse(tampered_man_bytes, status=200)
            fname = url.split("/")[-1]
            if "diagnostics/" in url:
                local_path = os.path.join(DIST_DIR, "diagnostics", fname)
            else:
                local_path = os.path.join(DIST_DIR, fname)
            if os.path.isfile(local_path):
                with open(local_path, "rb") as fh:
                    return MockResponse(fh.read(), status=200)
            return MockResponse("", status=404)

        res_tampered_man = verify_mirrors.verify_mirrors(exit_on_failure=False, urlopen_fn=mock_tampered_manifest_ruleset)
        self.assertFalse(res_tampered_man, "verify_mirrors must fail when remote manifest ruleset metadata is tampered!")

        # 7. Fault injection: Remote manifest package signature tampered
        tampered_pkg_dict = json.loads(valid_manifest_bytes.decode("utf-8"))
        tampered_pkg_dict["package_sha256"] = "f" * 64
        tampered_pkg_bytes = json.dumps(tampered_pkg_dict).encode("utf-8")

        def mock_tampered_pkg(req, **kwargs):
            url = req.full_url if hasattr(req, "full_url") else str(req)
            if "manifest.json" in url:
                return MockResponse(tampered_pkg_bytes, status=200)
            fname = url.split("/")[-1]
            if "diagnostics/" in url:
                local_path = os.path.join(DIST_DIR, "diagnostics", fname)
            else:
                local_path = os.path.join(DIST_DIR, fname)
            if os.path.isfile(local_path):
                with open(local_path, "rb") as fh:
                    return MockResponse(fh.read(), status=200)
            return MockResponse("", status=404)

        res_tampered_pkg = verify_mirrors.verify_mirrors(exit_on_failure=False, urlopen_fn=mock_tampered_pkg)
        self.assertFalse(res_tampered_pkg, "verify_mirrors must fail when remote manifest package signature is tampered!")

        # 8. Clean pass: Mock local dist files served accurately
        def mock_clean_pass(req, **kwargs):
            url = req.full_url if hasattr(req, "full_url") else str(req)
            if "manifest.json" in url:
                return MockResponse(valid_manifest_bytes, status=200)
            fname = url.split("/")[-1]
            if "diagnostics/" in url:
                local_path = os.path.join(DIST_DIR, "diagnostics", fname)
            else:
                local_path = os.path.join(DIST_DIR, fname)
            if os.path.isfile(local_path):
                with open(local_path, "rb") as fh:
                    return MockResponse(fh.read(), status=200)
            return MockResponse("", status=404)

        res_clean = verify_mirrors.verify_mirrors(exit_on_failure=False, urlopen_fn=mock_clean_pass)
        self.assertTrue(res_clean, "verify_mirrors must return True when all mirrors serve matching files!")

        # 9. Fault injection: Remote manifest missing diagnostic_artifacts
        missing_diag_dict = json.loads(valid_manifest_bytes.decode("utf-8"))
        missing_diag_dict.pop("diagnostic_artifacts", None)
        missing_diag_bytes = json.dumps(missing_diag_dict).encode("utf-8")

        def mock_missing_diag(req, **kwargs):
            url = req.full_url if hasattr(req, "full_url") else str(req)
            if "manifest.json" in url:
                return MockResponse(missing_diag_bytes, status=200)
            fname = url.split("/")[-1]
            local_path = os.path.join(DIST_DIR, fname)
            if os.path.isfile(local_path):
                with open(local_path, "rb") as fh:
                    return MockResponse(fh.read(), status=200)
            return MockResponse("", status=404)

        res_missing_diag = verify_mirrors.verify_mirrors(exit_on_failure=False, urlopen_fn=mock_missing_diag)
        self.assertFalse(res_missing_diag, "verify_mirrors must fail when remote manifest lacks diagnostic_artifacts!")

        # 10. Fault injection: Remote manifest missing package_sha256
        missing_pkg_dict = json.loads(valid_manifest_bytes.decode("utf-8"))
        missing_pkg_dict.pop("package_sha256", None)
        missing_pkg_bytes = json.dumps(missing_pkg_dict).encode("utf-8")

        def mock_missing_pkg(req, **kwargs):
            url = req.full_url if hasattr(req, "full_url") else str(req)
            if "manifest.json" in url:
                return MockResponse(missing_pkg_bytes, status=200)
            fname = url.split("/")[-1]
            local_path = os.path.join(DIST_DIR, fname)
            if os.path.isfile(local_path):
                with open(local_path, "rb") as fh:
                    return MockResponse(fh.read(), status=200)
            return MockResponse("", status=404)

        res_missing_pkg = verify_mirrors.verify_mirrors(exit_on_failure=False, urlopen_fn=mock_missing_pkg)
        self.assertFalse(res_missing_pkg, "verify_mirrors must fail when remote manifest lacks package_sha256!")

        # 11. Fault injection: Local manifest pre-release with missing diagnostic_artifacts
        tmp_man_dir = os.path.join(TEST_TMP_DIR, "diag_test")
        os.makedirs(os.path.join(tmp_man_dir, "diagnostics"), exist_ok=True)
        bad_local_man_path = os.path.join(tmp_man_dir, "diagnostics", "manifest.json")
        with open(bad_local_man_path, "w", encoding="utf-8") as f:
            f.write(missing_diag_bytes.decode("utf-8"))
        res_local_missing_diag = verify_mirrors.verify_local_pre_release(
            dist_dir=DIST_DIR, manifest_path=bad_local_man_path, exit_on_failure=False
        )
        self.assertFalse(res_local_missing_diag, "verify_local_pre_release must fail when manifest lacks diagnostic_artifacts!")

        # 12. Fault injection: Local manifest pre-release with zeroed package_sha256
        zero_pkg_dict = json.loads(valid_manifest_bytes.decode("utf-8"))
        zero_pkg_dict["package_sha256"] = "0" * 64
        with open(bad_local_man_path, "w", encoding="utf-8") as f:
            f.write(json.dumps(zero_pkg_dict))
        res_local_zero_pkg = verify_mirrors.verify_local_pre_release(
            dist_dir=DIST_DIR, manifest_path=bad_local_man_path, exit_on_failure=False
        )
        self.assertFalse(res_local_zero_pkg, "verify_local_pre_release must fail when package_sha256 is zeroed/invalid!")

    def test_41_public_fixture_precedence_and_references(self):
        """Verify public 19-ruleset fixture structure, all 19 ruleset references, and 4-stage first-hit order."""
        fixture_path = os.path.join(BASE_DIR, "tests", "fixtures", "sample_order_19.fixture")
        self.assertTrue(os.path.isfile(fixture_path), "sample_order_19.fixture must exist in repository!")

        pipeline = simulate_hit.load_lcf_pipeline(fixture_path)
        self.assertIsNotNone(pipeline, f"Failed to load pipeline from {fixture_path}")
        remote_order = pipeline["remote_order"]

        # 1. Verify 19 rulesets are present
        self.assertEqual(len(remote_order), 19, f"Expected 19 rulesets in sample_order_19.fixture, got {len(remote_order)}")
        self.assertIn("Gaming.lsr", remote_order)
        self.assertIn("China-GeoIP.lsr", remote_order)
        self.assertIn("Lan.lsr", remote_order)

        # 2. Strict precedence assertions
        idx_yt = remote_order.index("YouTube.lsr")
        idx_gd = remote_order.index("GoogleDrive.lsr")
        idx_g = remote_order.index("Google.lsr")
        idx_lan = remote_order.index("Lan.lsr")
        idx_geoip = remote_order.index("China-GeoIP.lsr")
        idx_push = remote_order.index("Apple-Push.lsr")

        self.assertLess(idx_yt, idx_g, f"YouTube.lsr (idx {idx_yt}) must precede Google.lsr (idx {idx_g})")
        self.assertLess(idx_gd, idx_g, f"GoogleDrive.lsr (idx {idx_gd}) must precede Google.lsr (idx {idx_g})")
        self.assertLess(idx_lan, idx_geoip, f"Lan.lsr (idx {idx_lan}) must precede China-GeoIP.lsr (idx {idx_geoip})")
        self.assertLess(idx_push, idx_geoip, f"Apple-Push.lsr (idx {idx_push}) must precede China-GeoIP.lsr (idx {idx_geoip})")

        # 3. 4-Stage First-Hit Simulation
        rules_by_file = simulate_hit.load_dist_rules(remote_order)
        local_rules = pipeline.get("local_rules")

        test_targets = {
            "youtube-ui.l.google.com": "YouTube.lsr",
            "drive.google.com": "GoogleDrive.lsr",
            "google.com": "Google.lsr",
            "119.147.195.212": "China-GeoIP.lsr",
            "240e:97c:2f:1::1": "China-GeoIP.lsr",
            "192.168.1.1": "Lan.lsr",
            "17.249.0.5": "Apple-Push.lsr"
        }

        for target, expected_set in test_targets.items():
            matches = simulate_hit.match_target(target, rules_by_file, local_rules=local_rules)
            self.assertTrue(len(matches) > 0, f"Target '{target}' had no match in sample_order_19.fixture")
            self.assertEqual(matches[0]["ruleset"], expected_set,
                             f"Target '{target}' hit {matches[0]['ruleset']}, expected {expected_set}")

    def test_42_verify_private_lcf_acceptance(self):
        """Regression tests for scripts/verify_private_lcf.py: preemption detection, plugin status, and sanitization."""
        import verify_private_lcf
        import io
        from contextlib import redirect_stdout

        fixture_path = os.path.join(BASE_DIR, "tests", "fixtures", "sample_order_19.fixture")
        self.assertTrue(os.path.isfile(fixture_path))

        # 1. Clean public fixture passes completely
        buf = io.StringIO()
        with redirect_stdout(buf):
            ok = verify_private_lcf.verify_private_lcf(fixture_path)
        self.assertTrue(ok, f"sample_order_19.fixture should pass verify_private_lcf! Output:\n{buf.getvalue()}")

        # 2. Local rule preemption: inject DOMAIN,drive.google.com,DIRECT
        with open(fixture_path, "r", encoding="utf-8") as f:
            content = f.read()
        preempt_content = content.replace("[Rule]\n", "[Rule]\nDOMAIN,drive.google.com,DIRECT\n")
        preempt_file = os.path.join(TEST_TMP_DIR, "preempt.fixture")
        with open(preempt_file, "w", encoding="utf-8") as f:
            f.write(preempt_content)

        buf = io.StringIO()
        with redirect_stdout(buf):
            res_preempt = verify_private_lcf.verify_private_lcf(preempt_file)
        self.assertFalse(res_preempt, "Local rule preemption must cause verify_private_lcf to fail!")
        self.assertIn("[ERR_LOCAL_PREEMPTION]", buf.getvalue())
        self.assertIn("drive.google.com", buf.getvalue())

        # 3. Missing file sanitization: no file path leaked, standardized error code
        nonexistent = os.path.join(TEST_TMP_DIR, "very_secret_user_path_nonexistent.lcf")
        buf = io.StringIO()
        with redirect_stdout(buf):
            res_missing = verify_private_lcf.verify_private_lcf(nonexistent)
        self.assertFalse(res_missing)
        out = buf.getvalue()
        self.assertIn("[ERR_FILE_NOT_FOUND]", out)
        self.assertNotIn("very_secret_user_path", out)

        # 4. Active plugin detection: must be UNVERIFIED and cannot grant full pass
        plugin_content = content + "\n[Plugin]\nhttps://example.com/rule_injector.plugin, tag=injector\n"
        plugin_file = os.path.join(TEST_TMP_DIR, "plugin.fixture")
        with open(plugin_file, "w", encoding="utf-8") as f:
            f.write(plugin_content)

        buf = io.StringIO()
        with redirect_stdout(buf):
            res_plugin = verify_private_lcf.verify_private_lcf(plugin_file)
        self.assertFalse(res_plugin, "verify_private_lcf must not grant full pass when plugins are active!")
        self.assertIn("Plugin Injected Rules: UNVERIFIED", buf.getvalue())
        self.assertIn("UNVERIFIED_PLUGINS", buf.getvalue())

        # 5. Fault injection: Zero remote rules in [Remote Rule] section
        zero_remote_content = re.sub(r'\[Remote Rule\].*', '[Remote Rule]\n# No remote rules here', content, flags=re.DOTALL)
        zero_remote_file = os.path.join(TEST_TMP_DIR, "zero_remote.fixture")
        with open(zero_remote_file, "w", encoding="utf-8") as f:
            f.write(zero_remote_content)
        buf = io.StringIO()
        with redirect_stdout(buf):
            res_zero = verify_private_lcf.verify_private_lcf(zero_remote_file)
        self.assertFalse(res_zero, "verify_private_lcf must fail when zero remote rulesets are present!")
        out_zero = buf.getvalue()
        self.assertIn("[ERR_ZERO_RULESETS]", out_zero)
        self.assertIn("[ERR_MISSING_RULESET]", out_zero)
        self.assertIn("[ERR_RULESET_COUNT]", out_zero)

        # 6. Fault injection: Disabled remote ruleset
        disabled_content = content.replace("tag=YouTube, enabled=true", "tag=YouTube, enabled=false")
        disabled_file = os.path.join(TEST_TMP_DIR, "disabled_ruleset.fixture")
        with open(disabled_file, "w", encoding="utf-8") as f:
            f.write(disabled_content)
        buf = io.StringIO()
        with redirect_stdout(buf):
            res_disabled = verify_private_lcf.verify_private_lcf(disabled_file)
        self.assertFalse(res_disabled, "verify_private_lcf must fail when a remote ruleset is disabled!")
        self.assertIn("[ERR_DISABLED_RULESET]", buf.getvalue())

        # 7. Fault injection: Duplicate remote ruleset
        dup_content = content.replace("tag=YouTube, enabled=true", "tag=YouTube, enabled=true\nhttps://raw.githubusercontent.com/o-ocn/loon-rules/main/dist/YouTube.lsr, policy=PROXY, tag=YouTube-Dup, enabled=true")
        dup_file = os.path.join(TEST_TMP_DIR, "dup_ruleset.fixture")
        with open(dup_file, "w", encoding="utf-8") as f:
            f.write(dup_content)
        buf = io.StringIO()
        with redirect_stdout(buf):
            res_dup = verify_private_lcf.verify_private_lcf(dup_file)
        self.assertFalse(res_dup, "verify_private_lcf must fail when duplicate remote rulesets exist!")
        self.assertIn("[ERR_DUPLICATE_RULESET]", buf.getvalue())

        # 8. Fault injection: Unauthorized / fake URL host (e.g. example.invalid)
        fake_url_content = content.replace(
            "https://raw.githubusercontent.com/o-ocn/loon-rules/main/dist/",
            "https://example.invalid/fake/"
        )
        fake_url_file = os.path.join(TEST_TMP_DIR, "fake_url.fixture")
        with open(fake_url_file, "w", encoding="utf-8") as f:
            f.write(fake_url_content)
        buf = io.StringIO()
        with redirect_stdout(buf):
            res_fake_url = verify_private_lcf.verify_private_lcf(fake_url_file)
        self.assertFalse(res_fake_url, "verify_private_lcf must fail when remote rulesets point to unauthorized URLs!")
        out_fake = buf.getvalue()
        self.assertIn("[ERR_INVALID_URL]", out_fake)
        self.assertNotIn("example.invalid", out_fake, "Unauthorized URL must NOT be echoed in output")

        # 9. Fault injection: Misplaced FINAL in [Remote Rule] section
        wrong_final_content = content.replace("FINAL, PROXY\n", "") + "\nFINAL, PROXY\n"
        wrong_final_file = os.path.join(TEST_TMP_DIR, "wrong_final.fixture")
        with open(wrong_final_file, "w", encoding="utf-8") as f:
            f.write(wrong_final_content)
        buf = io.StringIO()
        with redirect_stdout(buf):
            res_wrong_final = verify_private_lcf.verify_private_lcf(wrong_final_file)
        self.assertFalse(res_wrong_final, "verify_private_lcf must fail when FINAL is misplaced in [Remote Rule]!")
        out_wrong_final = buf.getvalue()
        self.assertIn("[ERR_FINAL_WRONG_SECTION]", out_wrong_final)
        self.assertIn("[ERR_FINAL_MISSING]", out_wrong_final)

        # 10. Fault injection: Duplicate FINAL in [Rule] section
        dup_final_content = content.replace("FINAL, PROXY", "FINAL, PROXY\nFINAL, DIRECT")
        dup_final_file = os.path.join(TEST_TMP_DIR, "dup_final.fixture")
        with open(dup_final_file, "w", encoding="utf-8") as f:
            f.write(dup_final_content)
        buf = io.StringIO()
        with redirect_stdout(buf):
            res_dup_final = verify_private_lcf.verify_private_lcf(dup_final_file)
        self.assertFalse(res_dup_final, "verify_private_lcf must fail when multiple FINAL rules exist!")
        self.assertIn("[ERR_FINAL_DUPLICATE]", buf.getvalue())

        # 11. Fault injection: Rule positioned after FINAL in [Rule] section
        after_final_content = content.replace("FINAL, PROXY", "FINAL, PROXY\nDOMAIN,after-final.example.com,DIRECT")
        after_final_file = os.path.join(TEST_TMP_DIR, "after_final.fixture")
        with open(after_final_file, "w", encoding="utf-8") as f:
            f.write(after_final_content)
        buf = io.StringIO()
        with redirect_stdout(buf):
            res_after_final = verify_private_lcf.verify_private_lcf(after_final_file)
        self.assertFalse(res_after_final, "verify_private_lcf must fail when a rule appears after FINAL in [Rule]!")
        self.assertIn("[ERR_FINAL_NOT_LAST]", buf.getvalue())

        # 12. Unexpected ruleset filename sanitization: name must not leak into output
        unexpected_content = content.replace(
            "[Remote Rule]\n",
            "[Remote Rule]\nhttps://raw.githubusercontent.com/o-ocn/loon-rules/main/dist/SecretRuleset_User123.lsr, policy=PROXY, tag=Secret, enabled=true\n"
        )
        unexpected_file = os.path.join(TEST_TMP_DIR, "unexpected.fixture")
        with open(unexpected_file, "w", encoding="utf-8") as f:
            f.write(unexpected_content)
        buf = io.StringIO()
        with redirect_stdout(buf):
            res_unexpected = verify_private_lcf.verify_private_lcf(unexpected_file)
        self.assertFalse(res_unexpected, "verify_private_lcf must fail when unexpected rulesets exist!")
        out_unexp = buf.getvalue()
        self.assertIn("[ERR_UNEXPECTED_RULESET]", out_unexp)
        self.assertNotIn("SecretRuleset_User123", out_unexp, "Non-standard ruleset name must NOT be leaked")

        # 13. Verified backup mirror (fastly.jsdelivr.net) passes completely
        backup_content = content.replace(
            "https://raw.githubusercontent.com/o-ocn/loon-rules/main/dist/",
            "https://fastly.jsdelivr.net/gh/o-ocn/loon-rules@main/dist/"
        )
        backup_file = os.path.join(TEST_TMP_DIR, "backup_mirror.fixture")
        with open(backup_file, "w", encoding="utf-8") as f:
            f.write(backup_content)
        buf = io.StringIO()
        with redirect_stdout(buf):
            res_backup = verify_private_lcf.verify_private_lcf(backup_file)
        self.assertTrue(res_backup, f"fastly.jsdelivr.net backup fixture should pass verify_private_lcf! Output:\n{buf.getvalue()}")

        # 14. Fault injection: URL with query token (?token=fixture_secret)
        query_token_content = content.replace(
            "YouTube.lsr, policy=PROXIES",
            "YouTube.lsr?token=fixture_secret, policy=PROXIES"
        )
        query_token_file = os.path.join(TEST_TMP_DIR, "query_token.fixture")
        with open(query_token_file, "w", encoding="utf-8") as f:
            f.write(query_token_content)
        buf = io.StringIO()
        with redirect_stdout(buf):
            res_query = verify_private_lcf.verify_private_lcf(query_token_file)
        self.assertFalse(res_query, "verify_private_lcf must fail when ruleset URL contains query parameters!")
        out_query = buf.getvalue()
        self.assertIn("[ERR_INVALID_URL]", out_query)
        self.assertNotIn("fixture_secret", out_query, "Secret query parameter must NOT be leaked in output")
        self.assertNotIn("?token=", out_query, "Query string syntax must NOT be leaked in output")

        # 15. Fault injection: URL with userinfo / credentials in netloc
        userinfo_content = backup_content.replace(
            "https://fastly.jsdelivr.net",
            "https://fixture_secret@fastly.jsdelivr.net"
        )
        userinfo_file = os.path.join(TEST_TMP_DIR, "userinfo.fixture")
        with open(userinfo_file, "w", encoding="utf-8") as f:
            f.write(userinfo_content)
        buf = io.StringIO()
        with redirect_stdout(buf):
            res_userinfo = verify_private_lcf.verify_private_lcf(userinfo_file)
        self.assertFalse(res_userinfo, "verify_private_lcf must fail when ruleset URL contains userinfo/credentials!")
        out_userinfo = buf.getvalue()
        self.assertIn("[ERR_INVALID_URL]", out_userinfo)
        self.assertNotIn("fixture_secret", out_userinfo, "Userinfo credentials must NOT be leaked in output")

        # 16. Fault injection: URL with fragment and unexpected port
        frag_content = content.replace(
            "YouTube.lsr, policy=PROXIES",
            "YouTube.lsr#fixture_fragment, policy=PROXIES"
        )
        frag_file = os.path.join(TEST_TMP_DIR, "fragment.fixture")
        with open(frag_file, "w", encoding="utf-8") as f:
            f.write(frag_content)
        buf = io.StringIO()
        with redirect_stdout(buf):
            res_frag = verify_private_lcf.verify_private_lcf(frag_file)
        self.assertFalse(res_frag, "verify_private_lcf must fail when ruleset URL contains a fragment!")
        out_frag = buf.getvalue()
        self.assertIn("[ERR_INVALID_URL]", out_frag)
        self.assertNotIn("fixture_fragment", out_frag)

        port_content = content.replace(
            "https://raw.githubusercontent.com/",
            "https://raw.githubusercontent.com:8443/"
        )
        port_file = os.path.join(TEST_TMP_DIR, "port.fixture")
        with open(port_file, "w", encoding="utf-8") as f:
            f.write(port_content)
        buf = io.StringIO()
        with redirect_stdout(buf):
            res_port = verify_private_lcf.verify_private_lcf(port_file)
        self.assertFalse(res_port, "verify_private_lcf must fail when ruleset URL has non-standard port!")
        out_port = buf.getvalue()
        self.assertIn("[ERR_INVALID_URL]", out_port)
        self.assertNotIn("8443", out_port)

        # 17. Fault injection: Unverified jsDelivr subdomains
        for unverified_host in ["cdn.jsdelivr.net", "testingcf.jsdelivr.net", "evil.jsdelivr.net"]:
            bad_cdn_content = backup_content.replace(
                "https://fastly.jsdelivr.net",
                f"https://{unverified_host}"
            )
            bad_cdn_file = os.path.join(TEST_TMP_DIR, f"bad_cdn_{unverified_host}.fixture")
            with open(bad_cdn_file, "w", encoding="utf-8") as f:
                f.write(bad_cdn_content)
            buf = io.StringIO()
            with redirect_stdout(buf):
                res_bad_cdn = verify_private_lcf.verify_private_lcf(bad_cdn_file)
            self.assertFalse(res_bad_cdn, f"verify_private_lcf must reject unverified host: {unverified_host}")
            out_bad_cdn = buf.getvalue()
            self.assertIn("[ERR_INVALID_URL]", out_bad_cdn)
            self.assertNotIn(unverified_host, out_bad_cdn, f"Host {unverified_host} must NOT be echoed in failure report")

        # 18. Direct unit validation of validate_ruleset_url contract
        self.assertTrue(verify_private_lcf.validate_ruleset_url("https://raw.githubusercontent.com/o-ocn/loon-rules/main/dist/YouTube.lsr", "YouTube.lsr")[0])
        self.assertTrue(verify_private_lcf.validate_ruleset_url("https://fastly.jsdelivr.net/gh/o-ocn/loon-rules@main/dist/YouTube.lsr", "YouTube.lsr")[0])
        self.assertFalse(verify_private_lcf.validate_ruleset_url("https://raw.githubusercontent.com/o-ocn/loon-rules/feature/expand-rulesets-v2/dist/YouTube.lsr", "YouTube.lsr")[0])
        self.assertFalse(verify_private_lcf.validate_ruleset_url("https://fastly.jsdelivr.net/gh/o-ocn/loon-rules@feature/expand-rulesets-v2/dist/YouTube.lsr", "YouTube.lsr")[0])

        # Negative unit tests: query, userinfo, fragment, non-443 port, unverified hosts, wrong branch, wrong filename
        self.assertFalse(verify_private_lcf.validate_ruleset_url("https://raw.githubusercontent.com/o-ocn/loon-rules/main/dist/YouTube.lsr?token=secret", "YouTube.lsr")[0])
        self.assertFalse(verify_private_lcf.validate_ruleset_url("https://secret@fastly.jsdelivr.net/gh/o-ocn/loon-rules@main/dist/YouTube.lsr", "YouTube.lsr")[0])
        self.assertFalse(verify_private_lcf.validate_ruleset_url("https://user:pass@raw.githubusercontent.com/o-ocn/loon-rules/main/dist/YouTube.lsr", "YouTube.lsr")[0])
        self.assertFalse(verify_private_lcf.validate_ruleset_url("https://raw.githubusercontent.com/o-ocn/loon-rules/main/dist/YouTube.lsr#frag", "YouTube.lsr")[0])
        self.assertFalse(verify_private_lcf.validate_ruleset_url("https://raw.githubusercontent.com:8443/o-ocn/loon-rules/main/dist/YouTube.lsr", "YouTube.lsr")[0])
        self.assertFalse(verify_private_lcf.validate_ruleset_url("https://cdn.jsdelivr.net/gh/o-ocn/loon-rules@main/dist/YouTube.lsr", "YouTube.lsr")[0])
        self.assertFalse(verify_private_lcf.validate_ruleset_url("https://evil.jsdelivr.net/gh/o-ocn/loon-rules@main/dist/YouTube.lsr", "YouTube.lsr")[0])
        self.assertFalse(verify_private_lcf.validate_ruleset_url("https://raw.githubusercontent.com/o-ocn/loon-rules/main/dist/Google.lsr", "YouTube.lsr")[0])
        self.assertFalse(verify_private_lcf.validate_ruleset_url("https://raw.githubusercontent.com/o-ocn/loon-rules/dev/dist/YouTube.lsr", "YouTube.lsr")[0])

    def test_43_shared_domain_and_conflict_checker(self):
        """Verify cross-border shared infrastructure checker, leak detection, and collision prevention."""
        import check_conflicts

        # 1. Clean real repository spec passes cleanly
        ok, errors, warnings = check_conflicts.check_conflicts(strict=True)
        self.assertTrue(ok, f"check_conflicts failed on repository: {errors}")
        self.assertEqual(len(errors), 0)

        # 2. Fault injection: Overseas exclusive domain leak into domestic ruleset
        tmp_dist = os.path.join(TEST_TMP_DIR, "dist_leak_test")
        os.makedirs(tmp_dist, exist_ok=True)
        for fn in os.listdir(DIST_DIR):
            if fn.endswith(".lsr"):
                shutil.copyfile(os.path.join(DIST_DIR, fn), os.path.join(tmp_dist, fn))

        # Inject overseas exclusive domain tiktok.com into China-Direct.lsr
        with open(os.path.join(tmp_dist, "China-Direct.lsr"), "a", encoding="utf-8") as f:
            f.write("DOMAIN-SUFFIX,tiktok.com\n")

        ok_leak, err_leak, _ = check_conflicts.check_conflicts(dist_dir=tmp_dist, strict=True)
        self.assertFalse(ok_leak, "check_conflicts must detect overseas exclusive domain leak!")
        self.assertTrue(any("tiktok.com" in e for e in err_leak))

        # 3. Fault injection: Overseas exclusive domain injected into DNS plugin
        tmp_dns = os.path.join(TEST_TMP_DIR, "bad_dns.lpx")
        with open(os.path.join(BASE_DIR, "plugins", "Loon-China-DNS.lpx"), "r", encoding="utf-8") as f:
            dns_c = f.read()
        dns_c += "\n*.tiktok.com = server:https://223.5.5.5/dns-query\n"
        with open(tmp_dns, "w", encoding="utf-8") as f:
            f.write(dns_c)

        ok_dns, err_dns, _ = check_conflicts.check_conflicts(dns_path=tmp_dns, strict=True)
        self.assertFalse(ok_dns, "check_conflicts must detect illegal DNS routing for overseas domains!")
        self.assertTrue(any("tiktok.com" in e for e in err_dns))

        # 4. Fault injection: Red line violation - *.apple.com injected into DNS plugin
        tmp_dns_apple = os.path.join(TEST_TMP_DIR, "bad_dns_apple.lpx")
        with open(os.path.join(BASE_DIR, "plugins", "Loon-China-DNS.lpx"), "r", encoding="utf-8") as f:
            dns_c_apple = f.read()
        dns_c_apple += "\n*.apple.com = server:https://223.5.5.5/dns-query\n"
        with open(tmp_dns_apple, "w", encoding="utf-8") as f:
            f.write(dns_c_apple)

        ok_apple_dns, err_apple_dns, _ = check_conflicts.check_conflicts(dns_path=tmp_dns_apple, strict=True)
        self.assertFalse(ok_apple_dns, "check_conflicts must detect red line violation for forbidden domestic DNS domains!")
        self.assertTrue(any("apple.com" in e for e in err_apple_dns))

    def test_44_china_personal_layer_and_overseas_isolation(self):
        """Verify Phase 1 China-Personal layer is ingested into China-Direct.lsr and overseas core assets are strictly isolated."""
        cd_path = os.path.join(DIST_DIR, "China-Direct.lsr")
        self.assertTrue(os.path.isfile(cd_path))
        with open(cd_path, "r", encoding="utf-8") as f:
            lines = [l.strip() for l in f if l.strip() and not l.startswith(("#", ";"))]
        cd_domains = set()
        for l in lines:
            parts = l.split(",")
            if len(parts) >= 2:
                cd_domains.add(parts[1].strip())

        # 1. Verify China-Personal 29 rules are present
        personal_path = os.path.join(BASE_DIR, "rules", "custom", "China-Personal.list")
        self.assertTrue(os.path.isfile(personal_path))
        with open(personal_path, "r", encoding="utf-8") as f:
            p_rules = [l.strip() for l in f if l.strip() and not l.startswith(("#", ";"))]
        for pr in p_rules:
            self.assertIn(pr, lines, f"Missing China-Personal rule in China-Direct.lsr: {pr}")

        # 2. Verify overseas core services are completely absent in China-Direct
        content = "\n".join(lines).lower()
        forbidden_keywords = ["google", "openai", "telegram", "github"]
        for kw in forbidden_keywords:
            self.assertNotIn(kw, content, f"Violation: '{kw}' leaked into China-Direct.lsr!")

        # 3. Verify specific overseas twin products are excluded
        excluded_domains = ["trip.com", "larksuite.com", "voovmeeting.com", "jtexpress.com"]
        for ed in excluded_domains:
            self.assertNotIn(ed, cd_domains, f"Violation: Excluded overseas twin domain '{ed}' found in China-Direct.lsr!")

    def test_45_domestic_plan_21_9_boundaries(self):
        """Verify 2026-10-05 21-rule + 9-DNS batch boundaries, exact host isolation, and excluded domains."""
        cd_path = os.path.join(DIST_DIR, "China-Direct.lsr")
        with open(cd_path, "r", encoding="utf-8") as f:
            cd_lines = [l.strip() for l in f if l.strip() and not l.startswith(("#", ";"))]
        cd_set = set(cd_lines)

        # 1. Positive checks: All 21 rules are present in China-Direct.lsr
        expected_21_rules = [
            "DOMAIN-SUFFIX,tbcdn.cn",
            "DOMAIN-SUFFIX,taobaocdn.com",
            "DOMAIN-SUFFIX,mmstat.com",
            "DOMAIN-SUFFIX,iesdouyin.com",
            "DOMAIN-SUFFIX,y.gtimg.cn",
            "DOMAIN-SUFFIX,bmac.com.cn",
            "DOMAIN,cdnrefresh.ctdidcii.cn",
            "DOMAIN,img.bosszhipin.com",
            "DOMAIN-SUFFIX,zdmimg.com",
            "DOMAIN,cloud.dlife.cn",
            "DOMAIN,cdn.sm.cn",
            "DOMAIN,gjzwfw.www.gov.cn",
            "DOMAIN,res.wxqcloud.qq.com.cn",
            "DOMAIN,s3gw.cmbimg.cn",
            "DOMAIN,wwwcdn.cmbimg.cn",
            "DOMAIN,ctcdn.bestpay.cn",
            "DOMAIN,cdn.max-c.com",
            "DOMAIN,static.max-c.com",
            "DOMAIN,csv2.bankofchina.com",
            "DOMAIN,pic.bankofchina.com",
            "DOMAIN,srh.bankofchina.com"
        ]
        for r in expected_21_rules:
            self.assertIn(r, cd_set, f"Expected 21-batch rule missing from China-Direct.lsr: {r}")

        # 2. Strict exclusions and boundary checks: bcebos and broad suffixes must NOT be present
        forbidden_rules = [
            "DOMAIN,ndstatic.cdn.bcebos.com",
            "DOMAIN-SUFFIX,bcebos.com",
            "DOMAIN-SUFFIX,gov.cn",
            "DOMAIN-SUFFIX,bankofchina.com",
            "DOMAIN-SUFFIX,bosszhipin.com",
            "DOMAIN-SUFFIX,max-c.com",
            "DOMAIN-SUFFIX,dlife.cn",
            "DOMAIN-SUFFIX,cmbimg.cn",
            "DOMAIN-SUFFIX,bestpay.cn",
            "DOMAIN-SUFFIX,ctdidcii.cn",
            "DOMAIN-SUFFIX,sm.cn"
        ]
        for fr in forbidden_rules:
            self.assertNotIn(fr, cd_set, f"Forbidden boundary / broad suffix leaked into China-Direct.lsr: {fr}")

        # 3. Companion DNS: 9 entries present in plugins/Loon-China-DNS.lpx
        dns_path = os.path.join(BASE_DIR, "plugins", "Loon-China-DNS.lpx")
        with open(dns_path, "r", encoding="utf-8") as f:
            dns_content = f.read()
        expected_9_dns = [
            "*.taobaocdn.com = server:https://223.5.5.5/dns-query",
            "*.mmstat.com = server:https://223.5.5.5/dns-query",
            "img.bosszhipin.com = server:https://223.5.5.5/dns-query",
            "*.zdmimg.com = server:https://223.5.5.5/dns-query",
            "cdn.max-c.com = server:https://223.5.5.5/dns-query",
            "static.max-c.com = server:https://223.5.5.5/dns-query",
            "csv2.bankofchina.com = server:https://223.5.5.5/dns-query",
            "pic.bankofchina.com = server:https://223.5.5.5/dns-query",
            "srh.bankofchina.com = server:https://223.5.5.5/dns-query"
        ]
        for d in expected_9_dns:
            self.assertIn(d, dns_content, f"Expected DNS companion missing from Loon-China-DNS.lpx: {d}")

        # 4. Decisions ledger: All 21 rules recorded with valid APPROVED schema and boolean verified
        decisions_path = os.path.join(BASE_DIR, "history", "decisions.jsonl")
        with open(decisions_path, "r", encoding="utf-8") as f:
            ledger = [json.loads(line) for line in f if line.strip()]
        rule_to_dec = {entry["rule"]: entry for entry in ledger if "rule" in entry}
        for r in expected_21_rules:
            self.assertIn(r, rule_to_dec, f"Rule missing from decisions ledger: {r}")
            self.assertEqual(rule_to_dec[r].get("decision"), "APPROVED")
            self.assertIn("verified", rule_to_dec[r], f"Record missing verified field: {r}")
            self.assertIsInstance(rule_to_dec[r]["verified"], bool, f"verified field must be boolean: {r}")

        # 5. Real hit simulation on China-Direct.lsr (reusing scripts/simulate_hit.py)
        import simulate_hit
        cd_rules = simulate_hit.load_dist_rules(["China-Direct.lsr"])

        # 5a. Positive match verification:
        # DOMAIN exact rules match their respective exact hostnames
        exact_domain_targets = [
            "cdnrefresh.ctdidcii.cn",
            "img.bosszhipin.com",
            "cloud.dlife.cn",
            "cdn.sm.cn",
            "gjzwfw.www.gov.cn",
            "res.wxqcloud.qq.com.cn",
            "s3gw.cmbimg.cn",
            "wwwcdn.cmbimg.cn",
            "ctcdn.bestpay.cn",
            "cdn.max-c.com",
            "static.max-c.com",
            "csv2.bankofchina.com",
            "pic.bankofchina.com",
            "srh.bankofchina.com",
        ]
        for target in exact_domain_targets:
            m = simulate_hit.match_target(target, cd_rules)
            self.assertTrue(len(m) > 0, f"Expected positive hit in China-Direct for exact host: {target}")
            self.assertEqual(m[0]["ruleset"], "China-Direct.lsr")

        # DOMAIN-SUFFIX rules match both root domains and representative subdomains
        suffix_domain_targets = [
            ("tbcdn.cn", "img.tbcdn.cn"),
            ("taobaocdn.com", "img.taobaocdn.com"),
            ("mmstat.com", "log.mmstat.com"),
            ("iesdouyin.com", "api.iesdouyin.com"),
            ("y.gtimg.cn", "img.y.gtimg.cn"),
            ("bmac.com.cn", "app.bmac.com.cn"),
            ("zdmimg.com", "a.zdmimg.com"),
        ]
        for root, sub in suffix_domain_targets:
            m_root = simulate_hit.match_target(root, cd_rules)
            self.assertTrue(len(m_root) > 0, f"Expected positive hit in China-Direct for suffix root: {root}")
            self.assertEqual(m_root[0]["ruleset"], "China-Direct.lsr")
            m_sub = simulate_hit.match_target(sub, cd_rules)
            self.assertTrue(len(m_sub) > 0, f"Expected positive hit in China-Direct for suffix subdomain: {sub}")
            self.assertEqual(m_sub[0]["ruleset"], "China-Direct.lsr")

        # 5b. Negative boundary verification:
        # DOMAIN exact items must NOT match extra subdomains (strict host isolation for all 14 exact hosts)
        extra_subdomain_negatives = [
            f"probe.{host}" for host in exact_domain_targets
        ]
        for neg in extra_subdomain_negatives:
            m_neg = simulate_hit.match_target(neg, cd_rules)
            self.assertEqual(len(m_neg), 0, f"DOMAIN exact rule leaked to extra subdomain in China-Direct: {neg}")

        # Unapproved peers under the same root/brand must NOT enter China-Direct
        unapproved_brand_peers = [
            "another.bosszhipin.com",
            "unapproved.dlife.cn",
            "unapproved.sm.cn",
            "unapproved.bestpay.cn",
            "unapproved.ctdidcii.cn",
            "unapproved.bankofchina.com",
            "unapproved.max-c.com",
        ]
        for peer in unapproved_brand_peers:
            m_peer = simulate_hit.match_target(peer, cd_rules)
            self.assertEqual(len(m_peer), 0, f"Unapproved brand peer leaked into China-Direct: {peer}")

        # Excluded shared cloud / foreign twin targets must NOT enter China-Direct
        cloud_twin_negatives = [
            "ndstatic.cdn.bcebos.com",
            "sin.bcebos.com",
            "temu.com",
            "trip.com",
        ]
        for ctn in cloud_twin_negatives:
            m_ctn = simulate_hit.match_target(ctn, cd_rules)
            self.assertEqual(len(m_ctn), 0, f"Forbidden shared cloud / foreign twin matched China-Direct: {ctn}")

        # 5c. Memory-injection test: confirm boundary assertion catches broadened mutant rules
        for broadened_suffix in ["cdn.max-c.com", "gjzwfw.www.gov.cn", "res.wxqcloud.qq.com.cn"]:
            mutant_rules = [("China-Direct.lsr", [("DOMAIN-SUFFIX", broadened_suffix, f"DOMAIN-SUFFIX,{broadened_suffix}", 1)])]
            mutant_matches = simulate_hit.match_target(f"probe.{broadened_suffix}", mutant_rules)
            self.assertTrue(len(mutant_matches) > 0, f"Mutant rule must match probe.{broadened_suffix} to verify test boundary sensitivity")

    def test_46_common_app_reliability_and_boundaries(self):
        """Verify common app reliability boundaries and strict BCEBOS containment."""
        import simulate_hit
        rules_by_file = simulate_hit.load_dist_rules()

        # 1. Positive matches (must hit expected rulesets)
        test_targets = [
            ("api.xiaoheihe.cn", "China-Direct.lsr"),
            ("images.xiaoheihe.cn", "China-Direct.lsr"),
            ("cdn.max-c.com", "China-Direct.lsr"),
            ("static.max-c.com", "China-Direct.lsr"),
            ("com.max.xiaoheihe.localfont", "China-Direct.lsr"),
            ("mlvbdc.live.tlivesource.com", "China-Direct.lsr"),
            ("cl1.apple.com", "Apple-Direct.lsr"),
            ("cl2.apple.com", "Apple-Direct.lsr"),
            ("cl3.apple.com", "Apple-Direct.lsr"),
            ("cl4.apple.com", "Apple-Direct.lsr"),
            ("cl5.apple.com", "Apple-Direct.lsr"),
            ("cms.samsclub.cn", "China-Direct.lsr"),
            ("douyin.com", "China-Direct.lsr"),
            ("douyinpic.com", "China-Direct.lsr"),
            ("douyinvod.com", "China-Direct.lsr"),
            ("iesdouyin.com", "China-Direct.lsr"),
            ("vegslb.com", "China-Direct.lsr"),
            ("jspcdn.cn", "China-Direct.lsr"),
            ("weixin.qq.com", "China-Direct.lsr"),
            ("qpic.cn", "China-Direct.lsr"),
            ("res.wxqcloud.qq.com.cn", "China-Direct.lsr"),
            ("pinduoduo.com", "China-Direct.lsr"),
            ("yangkeduo.com", "China-Direct.lsr"),
            ("pddpic.com", "China-Direct.lsr"),
            ("taobao.com", "China-Direct.lsr"),
            ("alicdn.com", "China-Direct.lsr"),
            ("tbcdn.cn", "China-Direct.lsr"),
            ("taobaocdn.com", "China-Direct.lsr"),
            ("mmstat.com", "China-Direct.lsr"),
            ("umetrip.com", "China-Direct.lsr"),
            ("tieba.baidu.com", "China-Direct.lsr"),
            ("tb1.bdstatic.com", "China-Direct.lsr"),
            ("cmbchina.com", "China-Direct.lsr"),
            ("cmbimg.com", "China-Direct.lsr"),
            ("95516.com", "China-Direct.lsr"),
            ("unionpay.com", "China-Direct.lsr"),
            ("fuwu.nhsa.gov.cn", "China-Direct.lsr")
        ]

        # Keep the full reviewed service sample inventory in CI, including aliases/categories.
        with open(os.path.join(BASE_DIR, "config", "common_app_contract.json"), encoding="utf-8") as f:
            contract = json.load(f)
        self.assertEqual(contract["schema_version"], 1)
        services = contract["services"]
        self.assertTrue(services)
        self.assertEqual(len({app["id"] for app in services}), len(services))
        for app in services:
            self.assertTrue(app["name"])
            self.assertIn("reference_candidates", app)
            test_targets.extend((sample["host"], sample["ruleset"]) for sample in app["samples"])

        for target, expected_ruleset in test_targets:
            matches = simulate_hit.match_target(target, rules_by_file)
            self.assertTrue(len(matches) > 0, f"Expected match for {target}, got none")
            self.assertEqual(matches[0]["ruleset"], expected_ruleset, f"Expected {target} to hit {expected_ruleset}")

        import check_conflicts

        dns_entries = {entry["left"]: entry["right"]
                       for entry in check_conflicts.load_dns_plugin_entries()}
        for pattern in ("*.10010.com", "nd-static.bdstatic.com"):
            self.assertEqual(dns_entries[pattern], "server:https://223.5.5.5/dns-query")
        self.assertNotIn("*.bdstatic.com", dns_entries)

        # 2. Negative boundaries
        negatives = [
            ("steampowered.com", ["China-Direct.lsr", "Apple-Direct.lsr"]),
            ("probe.imgheybox.max-c.com", ["China-Direct.lsr"]),
            ("tiktok.com", ["China-Direct.lsr", "Apple-Direct.lsr"]),
            ("tv.apple.com", ["China-Direct.lsr", "Apple-Direct.lsr"]),
            ("bcebos.com", ["China-Direct.lsr", "Apple-Direct.lsr"]),
            ("test.bcebos.com", ["China-Direct.lsr", "Apple-Direct.lsr"]),
            ("netease.com", ["China-Direct.lsr", "Apple-Direct.lsr"]),
            ("global.netease.com", ["China-Direct.lsr", "Apple-Direct.lsr"]),
            ("kwai.com", ["China-Direct.lsr", "Apple-Direct.lsr"]),
            ("kwaicdn.com", ["China-Direct.lsr", "Apple-Direct.lsr"]),
            ("cmbwinglungbank.com", ["China-Direct.lsr", "Apple-Direct.lsr"]),
            ("cmbi.com.hk", ["China-Direct.lsr", "Apple-Direct.lsr"]),
            ("chinapayhongkong.com", ["China-Direct.lsr", "Apple-Direct.lsr"]),
            ("mi.com", ["China-Direct.lsr"]),
            ("xiaomi.com", ["China-Direct.lsr"]),
            ("de.api.io.mi.com", ["China-Direct.lsr"]),
            ("sg.api.io.mi.com", ["China-Direct.lsr"]),
            ("probe.api.io.mi.com", ["China-Direct.lsr"]),
            ("www.narwal.com", ["China-Direct.lsr"]),
            ("global.aqara.com", ["China-Direct.lsr"]),
            ("storage.ctyun.cn", ["China-Direct.lsr"]),
            ("samsclub.com", ["China-Direct.lsr"]),
            ("cl6.apple.com", ["Apple-Direct.lsr"]),
            ("cl.apple.com", ["Apple-Direct.lsr"]),
            ("com.another.localfont", ["China-Direct.lsr"]),
            ("probe.com.max.xiaoheihe.localfont", ["China-Direct.lsr"]),
            ("probe.mlvbdc.live.tlivesource.com", ["China-Direct.lsr"]),
            ("sdkdc.live.tlivesource.com", ["China-Direct.lsr"]),
            ("probe.cl1.apple.com", ["Apple-Direct.lsr"]),
            ("probe.cl2.apple.com", ["Apple-Direct.lsr"]),
            ("probe.cl3.apple.com", ["Apple-Direct.lsr"]),
            ("probe.cl4.apple.com", ["Apple-Direct.lsr"]),
            ("probe.cl5.apple.com", ["Apple-Direct.lsr"]),
            ("jtexpress.com", ["China-Direct.lsr"]),
            ("app.vimoto.com.tw", ["China-Direct.lsr"])
        ]

        def assert_isolation(candidate_rules):
            for target, forbidden_rulesets in negatives:
                forbidden_hits = [m for m in simulate_hit.match_target(target, candidate_rules)
                                  if m["ruleset"] in forbidden_rulesets]
                self.assertEqual(forbidden_hits, [], f"Forbidden domestic match for {target}")

        assert_isolation(rules_by_file)

        # 3. Comprehensive BCEBOS boundary scan on all China-Direct DOMAIN/DOMAIN-SUFFIX
        cd_path = os.path.join(DIST_DIR, "China-Direct.lsr")
        with open(cd_path, "r", encoding="utf-8") as f:
            cd_lines = [l.strip() for l in f if l.strip() and not l.startswith(("#", ";"))]

        for rule in cd_lines:
            parts = rule.split(",")
            if len(parts) >= 2 and parts[0] in ("DOMAIN", "DOMAIN-SUFFIX"):
                val = parts[1]
                self.assertNotIn("bcebos.com", val, f"Forbidden bcebos.com leaked into China-Direct: {rule}")

        # 4. Fault injection: prove precision
        for broadened_suffix, ruleset in [("cl1.apple.com", "Apple-Direct.lsr"),
                                          ("com.max.xiaoheihe.localfont", "China-Direct.lsr"),
                                          ("mlvbdc.live.tlivesource.com", "China-Direct.lsr"),
                                          ("api.io.mi.com", "China-Direct.lsr")]:
            mutant_rules = [(ruleset, [("DOMAIN-SUFFIX", broadened_suffix, f"DOMAIN-SUFFIX,{broadened_suffix}", 1)])]
            with self.assertRaises(AssertionError):
                assert_isolation(mutant_rules)

    def test_47_simulate_hit_no_lcf_fallback_and_metadata_masking(self):
        """Verify simulate_hit outputs unknown/unverified without lcf, and masks proxy correctly with lcf."""
        import io
        import simulate_hit
        from contextlib import redirect_stdout

        # Test 0: load_dist_rules explicit empty list
        self.assertEqual(simulate_hit.load_dist_rules(order=[]), [])

        # Test A: No match, no LCF -> outputs unknown/unverified, NO "FINAL,DIRECT" or fake success
        buf = io.StringIO()
        with redirect_stdout(buf):
            simulate_hit.simulate("completely-unmatched-unknown.xyz", [], local_rules=[], lcf_meta=None)
        out = buf.getvalue()

        self.assertNotIn("FINAL,DIRECT", out)
        self.assertNotIn("正常", out)
        self.assertIn("未知/未验证", out)
        self.assertIn("未提供", out)

        # Test B: With LCF meta
        mock_lcf = os.path.join(TEST_TMP_DIR, "mock_simulate.lcf")
        with open(mock_lcf, "w", encoding="utf-8") as f:
            f.write("[Rule]\nDOMAIN,known-direct.com,DIRECT\nDOMAIN,known-proxy.com,MySecretProxy\nFINAL,DefaultProxy\n")
        pipe = simulate_hit.load_lcf_pipeline(mock_lcf)

        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            simulate_hit.simulate("known-proxy.com", [], local_rules=pipe["local_rules"], lcf_meta=pipe)
        out2 = buf2.getvalue()
        self.assertNotIn("MySecretProxy", out2, "Secret proxy must be sanitized")
        self.assertIn("Local [Rule]", out2)
        self.assertIn("known-proxy.com", out2)

        buf3 = io.StringIO()
        with redirect_stdout(buf3):
            simulate_hit.simulate("completely-unmatched-unknown2.xyz", [], local_rules=pipe["local_rules"], lcf_meta=pipe)
        out3 = buf3.getvalue()
        self.assertNotIn("DefaultProxy", out3)
        self.assertIn("FINAL,PROXY", out3)
        self.assertIn("正常命中默认兜底规则", out3)

        direct_buf = io.StringIO()
        with redirect_stdout(direct_buf):
            simulate_hit.simulate("unmatched.example", [], lcf_meta={"final_policy": "DIRECT"})
        self.assertIn("FINAL,DIRECT", direct_buf.getvalue())

        # Test C: lcf_meta with has_final = False must output unknown
        unknown_buf = io.StringIO()
        with redirect_stdout(unknown_buf):
            simulate_hit.simulate("unmatched.example", [], lcf_meta={"has_final": False, "final_policy": "DIRECT"})
        out4 = unknown_buf.getvalue()
        self.assertNotIn("FINAL,DIRECT", out4)
        self.assertIn("未知/未验证", out4)

    def test_48_apple_cdn_exact_dns_delegation(self):
        import check_conflicts
        for pattern, expected in [(f"cl{i}.apple.com", True) for i in range(1, 6)] + [
            ("apple.com", False), ("*.apple.com", False), ("icloud.com", False),
            ("*.icloud.com", False), ("*.cl3.apple.com", False),
            ("probe.cl3.apple.com", False), ("idmsa.apple.com", False), ("cl6.apple.com", False)
        ]:
            with self.subTest(pattern=pattern):
                fixture = os.path.join(TEST_TMP_DIR, "cdn_dns.fixture")
                with open(fixture, "w", encoding="utf-8") as f:
                    f.write(f"[Host]\n{pattern} = server:https://223.5.5.5/dns-query\n")
                ok, errors, _ = check_conflicts.check_conflicts(dns_path=fixture, strict=True)
                self.assertEqual(ok, expected, errors)


    def test_49_bytedance_tme_service_families(self):
        # 1. 验证五截图首命中China-Direct及六根域，包括合成子域
        rules = simulate_hit.load_dist_rules()
        cases = [
            ("render.ecombdpage.com", "China-Direct.lsr", "ecombdpage.com"),
            ("lf6-font-sign.bytehwm.com", "China-Direct.lsr", "bytehwm.com"),
            ("img.tencentmusic.com", "China-Direct.lsr", "tencentmusic.com"),
            ("p.tencentmusic.com", "China-Direct.lsr", "tencentmusic.com"),
            ("ad.tencentmusic.com", "China-Direct.lsr", "tencentmusic.com"),
            ("ecombdpage.com", "China-Direct.lsr", "ecombdpage.com"),
            ("bytehwm.com", "China-Direct.lsr", "bytehwm.com"),
            ("ecombdimg.com", "China-Direct.lsr", "ecombdimg.com"),
            ("ecombdstatic.com", "China-Direct.lsr", "ecombdstatic.com"),
            ("ecombdvod.com", "China-Direct.lsr", "ecombdvod.com"),
            ("tencentmusic.com", "China-Direct.lsr", "tencentmusic.com"),
            ("lf3-font-sign.bytehwm.com", "China-Direct.lsr", "bytehwm.com"),
            ("cdn.ecombdimg.com", "China-Direct.lsr", "ecombdimg.com"),
            ("static.ecombdstatic.com", "China-Direct.lsr", "ecombdstatic.com"),
            ("video.ecombdvod.com", "China-Direct.lsr", "ecombdvod.com")
        ]
        for host, expected_set, expected_suffix in cases:
            with self.subTest(host=host):
                matches = simulate_hit.match_target(host, rules)
                self.assertTrue(matches, f"Expected match for {host}, got none")
                self.assertEqual(matches[0]["ruleset"], expected_set)
                self.assertEqual(matches[0]["rule"], f"DOMAIN-SUFFIX,{expected_suffix}")

        # 2. 海外/跨域负例隔离
        negatives = [
            ("larksuite.com", ["China-Direct.lsr", "Apple-Direct.lsr", "AI-China-Direct.lsr"]),
            ("larksuitecdn.com", ["China-Direct.lsr", "Apple-Direct.lsr", "AI-China-Direct.lsr"]),
            ("mobilelegends.com", ["China-Direct.lsr", "Apple-Direct.lsr", "AI-China-Direct.lsr"]),
            ("moonton.com", ["China-Direct.lsr", "Apple-Direct.lsr", "AI-China-Direct.lsr"]),
            ("tiktok.com", ["China-Direct.lsr", "Apple-Direct.lsr", "AI-China-Direct.lsr"]),
            ("byteoversea.com", ["China-Direct.lsr", "Apple-Direct.lsr", "AI-China-Direct.lsr"]),
            ("joox.com", ["China-Direct.lsr", "Apple-Direct.lsr", "AI-China-Direct.lsr"]),
            ("wetv.vip", ["China-Direct.lsr", "Apple-Direct.lsr", "AI-China-Direct.lsr"]),
            ("api.revenuecat.com", ["China-Direct.lsr", "Apple-Direct.lsr", "AI-China-Direct.lsr"]),
            ("o33249.ingest.us.sentry.io", ["China-Direct.lsr", "Apple-Direct.lsr", "AI-China-Direct.lsr"]),
            ("www.nsloon.com", ["China-Direct.lsr", "Apple-Direct.lsr", "AI-China-Direct.lsr"]),
            ("tencentmusic.com.evil.example", ["China-Direct.lsr", "Apple-Direct.lsr", "AI-China-Direct.lsr"])
        ]
        def assert_isolation(candidate_rules):
            for target, forbidden_rulesets in negatives:
                forbidden_hits = [m for m in simulate_hit.match_target(target, candidate_rules)
                                  if m["ruleset"] in forbidden_rulesets]
                self.assertEqual(forbidden_hits, [], f"Forbidden domestic match for {target}")

        assert_isolation(rules)

        # 3. 隔离断言验证扩大成 DOMAIN-SUFFIX,com 的故障注入确实被拦 (模拟规则被破坏)
        mutant_rules = [("China-Direct.lsr", [("DOMAIN-SUFFIX", "com", "DOMAIN-SUFFIX,com", 1)])]
        with self.assertRaises(AssertionError):
            assert_isolation(mutant_rules)

        # 4. 真实插件 Host 验证
        plugin_path = os.path.join(BASE_DIR, "plugins", "Loon-China-DNS.lpx")
        with open(plugin_path, "r", encoding="utf-8") as f:
            plugin_content = f.read()

        required_dns = [
            "*.bytehwm.com", "*.ecombdpage.com", "*.ecombdimg.com",
            "*.ecombdstatic.com", "*.ecombdvod.com", "*.tencentmusic.com"
        ]
        for d in required_dns:
            self.assertIn(f"{d} = server:https://223.5.5.5/dns-query", plugin_content, f"Missing {d} routing in real plugin")

        # 5. DNS 故障夹具验证
        import check_conflicts
        for pattern, expected in [
            ("*.bytehwm.com", True),
            ("*.tencentmusic.com", True),
            ("*.com", False),
            ("*.cn", True)
        ]:
            with self.subTest(pattern=pattern):
                fixture = os.path.join(TEST_TMP_DIR, "cdn_dns.fixture")
                with open(fixture, "w", encoding="utf-8") as f:
                    f.write(f"[Host]\n{pattern} = server:https://223.5.5.5/dns-query\n")
                ok, errors, _ = check_conflicts.check_conflicts(dns_path=fixture, strict=True)
                self.assertEqual(ok, expected, errors)

    def test_50_apple_two_hosts_bounded_trial(self):
        """Verify pancake.apple.com and tr.iadsdk.apple.com exact DOMAIN match, isolation, and DNS guards."""
        # 1. 验证两精确主机首命中 Apple-Direct.lsr (严格 DOMAIN,host，非 DOMAIN-SUFFIX)
        rules = simulate_hit.load_dist_rules()
        exact_hosts = ["pancake.apple.com", "tr.iadsdk.apple.com"]
        for host in exact_hosts:
            with self.subTest(exact_host=host):
                matches = simulate_hit.match_target(host, rules)
                # simulate_hit.match_target 返回字典列表，非字符串
                self.assertTrue(matches, f"Expected match for {host}, got none")
                self.assertEqual(matches[0]["ruleset"], "Apple-Direct.lsr")
                self.assertEqual(matches[0]["type"], "DOMAIN")
                self.assertEqual(matches[0]["value"], host)
                self.assertEqual(matches[0]["rule"], f"DOMAIN,{host}")

        # 2. 委托子域与伪装后缀严禁命中任何国内直连规则 (China-Direct, Apple-Direct, AI-China-Direct)
        domestic_rulesets = {"China-Direct.lsr", "Apple-Direct.lsr", "AI-China-Direct.lsr"}
        delegated_and_spoofed = [
            "sub.pancake.apple.com",
            "probe.pancake.apple.com",
            "api.pancake.apple.com",
            "sub.tr.iadsdk.apple.com",
            "probe.tr.iadsdk.apple.com",
            "api.tr.iadsdk.apple.com",
            "pancake.apple.com.evil.example",
            "tr.iadsdk.apple.com.evil.example",
            "pancake.apple.com.attacker.com",
            "tr.iadsdk.apple.com.spoof.org",
        ]
        def assert_domestic_isolation(candidate_rules):
            for target in delegated_and_spoofed:
                forbidden_hits = [m for m in simulate_hit.match_target(target, candidate_rules)
                                  if m["ruleset"] in domestic_rulesets]
                self.assertEqual(forbidden_hits, [], f"Forbidden domestic match for {target}: {forbidden_hits}")

        assert_domestic_isolation(rules)

        # 3. 故障注入变异测试：确保当新 DOMAIN 被变异为 DOMAIN-SUFFIX (匹配子域) 时断言确实失败
        mutant_pancake = [("Apple-Direct.lsr", [("DOMAIN-SUFFIX", "pancake.apple.com", "DOMAIN-SUFFIX,pancake.apple.com", 1)])]
        with self.assertRaises(AssertionError):
            assert_domestic_isolation(mutant_pancake)

        mutant_tr = [("Apple-Direct.lsr", [("DOMAIN-SUFFIX", "tr.iadsdk.apple.com", "DOMAIN-SUFFIX,tr.iadsdk.apple.com", 1)])]
        with self.assertRaises(AssertionError):
            assert_domestic_isolation(mutant_tr)

        # 4. 验证真实 DNS 插件中两精确条目且无通配符映射
        plugin_path = os.path.join(BASE_DIR, "plugins", "Loon-China-DNS.lpx")
        with open(plugin_path, "r", encoding="utf-8") as f:
            plugin_content = f.read()

        for host in exact_hosts:
            self.assertIn(f"{host} = server:https://223.5.5.5/dns-query", plugin_content, f"Missing exact entry for {host} in real plugin")

        # 严格禁止通配符及泛域名映射行
        self.assertNotIn("*.pancake.apple.com =", plugin_content)
        self.assertNotIn("*.tr.iadsdk.apple.com =", plugin_content)
        self.assertNotIn("*.iadsdk.apple.com =", plugin_content)
        self.assertNotIn("*.apple.com =", plugin_content)

        # 验证已解析的 DNS 插件映射条目中包含两精确主机，且不包含通配符
        import check_conflicts
        plugin_hosts = check_conflicts.load_dns_plugin_hosts(plugin_path, preserve_patterns=True)
        for host in exact_hosts:
            self.assertIn(host, plugin_hosts)
        self.assertNotIn("*.pancake.apple.com", plugin_hosts)
        self.assertNotIn("*.tr.iadsdk.apple.com", plugin_hosts)
        self.assertNotIn("*.iadsdk.apple.com", plugin_hosts)
        self.assertNotIn("*.apple.com", plugin_hosts)

        # 5. DNS 冲突检查器夹具验证 (2个精确放行正例，11个红线负例)
        import check_conflicts
        fixture_cases = [
            # Positives (精确放行)
            ("pancake.apple.com", True),
            ("tr.iadsdk.apple.com", True),
            # Negatives (严禁放行)
            ("apple.com", False),
            ("*.apple.com", False),
            ("icloud.com", False),
            ("*.icloud.com", False),
            ("iadsdk.apple.com", False),
            ("*.iadsdk.apple.com", False),
            ("*.pancake.apple.com", False),
            ("*.tr.iadsdk.apple.com", False),
            ("probe.pancake.apple.com", False),
            ("probe.tr.iadsdk.apple.com", False),
            ("*.com", False),
        ]
        for pattern, expected in fixture_cases:
            with self.subTest(fixture_pattern=pattern):
                fixture = os.path.join(TEST_TMP_DIR, "apple_two_hosts_dns.fixture")
                with open(fixture, "w", encoding="utf-8") as f:
                    f.write(f"[Host]\n{pattern} = server:https://223.5.5.5/dns-query\n")
                ok, errors, _ = check_conflicts.check_conflicts(dns_path=fixture, strict=True)
                self.assertEqual(ok, expected, f"Pattern '{pattern}' expected ok={expected}, got {ok} with errors: {errors}")

    def test_51_guzzoni_smoot_siri_trial(self):
        """Verify guzzoni.smoot.apple.com exact DOMAIN match, domestic isolation, fault injection, and DNS guards."""
        # 1. 真实 simulate_hit 首命中 Apple-Direct.lsr (严格 DOMAIN,host，非 DOMAIN-SUFFIX)
        rules = simulate_hit.load_dist_rules()
        target_host = "guzzoni.smoot.apple.com"
        matches = simulate_hit.match_target(target_host, rules)
        self.assertTrue(matches, f"Expected match for {target_host}, got none")
        self.assertEqual(matches[0]["ruleset"], "Apple-Direct.lsr")
        self.assertEqual(matches[0]["type"], "DOMAIN")
        self.assertEqual(matches[0]["value"], target_host)
        self.assertEqual(matches[0]["rule"], f"DOMAIN,{target_host}")

        # 2. probe子域、同族未批准域、伪装后缀、其他五个截图主机严禁误入任何国内直连规则 (China-Direct, Apple-Direct, AI-China-Direct)
        domestic_rulesets = {"China-Direct.lsr", "Apple-Direct.lsr", "AI-China-Direct.lsr"}
        negative_targets = [
            # 子域
            "sub.guzzoni.smoot.apple.com",
            "probe.guzzoni.smoot.apple.com",
            "api.guzzoni.smoot.apple.com",
            # 同族未批准域 / 父域 / 根域
            "smoot.apple.com",
            "apple.com",
            "other.smoot.apple.com",
            "v.aaplimg.com",
            "guzzoni-smoot.v.aaplimg.com",
            # 伪装后缀
            "guzzoni.smoot.apple.com.evil.example",
            "guzzoni.smoot.apple.com.attacker.com",
            "guzzoni.smoot.apple.com.spoof.org",
            # 其他五个截图主机 (继续现有代理兜底，不误直连)
            "openaiassets.z19.web.core.windows.net",
            "api.revenuecat.com",
            "o33249.ingest.us.sentry.io",
            "www.nsloon.com",
            "m.hotmail.com",
        ]
        def assert_domestic_isolation(candidate_rules):
            for target in negative_targets:
                forbidden_hits = [m for m in simulate_hit.match_target(target, candidate_rules)
                                  if m["ruleset"] in domestic_rulesets]
                self.assertEqual(forbidden_hits, [], f"Forbidden domestic match for {target}: {forbidden_hits}")

        assert_domestic_isolation(rules)

        # 3. 内存故障注入变异测试：确保当 DOMAIN 变异为 DOMAIN-SUFFIX (匹配子域) 时负向断言确实失败
        mutant_suffix = [("Apple-Direct.lsr", [("DOMAIN-SUFFIX", "guzzoni.smoot.apple.com", "DOMAIN-SUFFIX,guzzoni.smoot.apple.com", 1)])]
        with self.assertRaises(AssertionError):
            assert_domestic_isolation(mutant_suffix)

        mutant_smoot = [("Apple-Direct.lsr", [("DOMAIN-SUFFIX", "smoot.apple.com", "DOMAIN-SUFFIX,smoot.apple.com", 1)])]
        with self.assertRaises(AssertionError):
            assert_domestic_isolation(mutant_smoot)

        # 4. 验证真实 DNS 插件中精确条目，且 source 和 dist 一致
        plugin_src_path = os.path.join(BASE_DIR, "plugins", "Loon-China-DNS.lpx")
        plugin_dist_path = os.path.join(DIST_DIR, "plugins", "Loon-China-DNS.lpx")

        with open(plugin_src_path, "r", encoding="utf-8") as f:
            src_content = f.read()

        self.assertIn("guzzoni.smoot.apple.com = server:https://223.5.5.5/dns-query", src_content, "Missing exact entry in source plugin")
        self.assertNotIn("*.guzzoni.smoot.apple.com =", src_content)
        self.assertNotIn("*.smoot.apple.com =", src_content)
        self.assertNotIn("*.v.aaplimg.com =", src_content)
        self.assertNotIn("*.aaplimg.com =", src_content)

        self.assertTrue(os.path.isfile(plugin_dist_path), "Compiled DNS plugin must exist")
        with open(plugin_dist_path, "r", encoding="utf-8") as f:
            dist_content = f.read()
        self.assertEqual(src_content, dist_content, "source and dist plugins must be identical")

        # 验证已解析的 DNS 插件映射条目中包含精确主机，且不包含通配符
        import check_conflicts
        plugin_hosts = check_conflicts.load_dns_plugin_hosts(plugin_src_path, preserve_patterns=True)
        self.assertIn("guzzoni.smoot.apple.com", plugin_hosts)
        self.assertNotIn("*.guzzoni.smoot.apple.com", plugin_hosts)
        self.assertNotIn("*.smoot.apple.com", plugin_hosts)
        self.assertNotIn("smoot.apple.com", plugin_hosts)

        # 5. DNS 冲突检查器夹具验证 (精确放行正例，红线负例包含子域/父域/通配/wildcard-ancestor)
        fixture_cases = [
            # Positives (精确放行)
            ("guzzoni.smoot.apple.com", True),
            # Negatives (严禁放行：父域、祖先域、通配及子域)
            ("apple.com", False),
            ("*.apple.com", False),
            ("icloud.com", False),
            ("*.icloud.com", False),
            ("smoot.apple.com", False),
            ("*.smoot.apple.com", False),
            ("*.guzzoni.smoot.apple.com", False),
            ("probe.guzzoni.smoot.apple.com", False),
            ("sub.guzzoni.smoot.apple.com", False),
            ("api.guzzoni.smoot.apple.com", False),
            ("*.com", False),
        ]
        for pattern, expected in fixture_cases:
            with self.subTest(fixture_pattern=pattern):
                fixture = os.path.join(TEST_TMP_DIR, "guzzoni_smoot_dns.fixture")
                with open(fixture, "w", encoding="utf-8") as f:
                    f.write(f"[Host]\n{pattern} = server:https://223.5.5.5/dns-query\n")
                ok, errors, _ = check_conflicts.check_conflicts(dns_path=fixture, strict=True)
                self.assertEqual(ok, expected, f"Pattern '{pattern}' expected ok={expected}, got {ok} with errors: {errors}")

        # 6. 决策账本契约：本轮新试行值false另行验收；允许将来真实验证后改为true
        decisions_path = os.path.join(BASE_DIR, "history", "decisions.jsonl")
        with open(decisions_path, "r", encoding="utf-8") as f:
            ledger = [json.loads(line) for line in f if line.strip()]
        rule_to_dec = {entry["rule"]: entry for entry in ledger if "rule" in entry}
        self.assertIn("DOMAIN,guzzoni.smoot.apple.com", rule_to_dec, "Missing guzzoni.smoot.apple.com in decisions ledger")
        dec = rule_to_dec["DOMAIN,guzzoni.smoot.apple.com"]
        self.assertEqual(dec.get("decision"), "APPROVED")
        self.assertEqual(dec.get("scope"), "EXACT_APP_SERVICE")
        self.assertIsInstance(dec.get("verified"), bool)
        self.assertEqual(dec.get("recheck_interval_days"), 180)

    def test_52_china_baseline_guard_and_behavior_probes(self):
        """Verify China-Baseline static layer integrity, strict boundary guards, real probe behaviors, and mutation fault injection."""
        baseline_path = os.path.join(BASE_DIR, "rules", "custom", "China-Baseline.list")
        self.assertTrue(os.path.isfile(baseline_path), "rules/custom/China-Baseline.list must exist")

        # 1. 真实编译 dist 正向首命中验证：审定新增服务在真实编译 dist 中首命中必须为 China-Direct
        rules = simulate_hit.load_dist_rules()
        positive_services = [
            "didistatic.com",
            "ceair.com",
            "csair.com",
            "hnair.com",
            "ngacn.cc",
            "douban.fm",
            "8008205555.com",
        ]
        for host in positive_services:
            m = simulate_hit.match_target(host, rules)
            self.assertTrue(len(m) > 0, f"Expected match for positive service host {host}")
            self.assertEqual(m[0]["ruleset"], "China-Direct.lsr",
                             f"Host {host} must first-hit China-Direct.lsr, got {m[0]['ruleset']}")

        # 2. 真实 simulate_hit 负向首命中隔离验证：海外、共享云、正则排除及出海暂缓域严禁误入国内直连 (保持为 FINAL)
        domestic_rulesets = {"China-Direct.lsr", "Apple-Direct.lsr", "AI-China-Direct.lsr"}
        critical_negative_targets = [
            # 真实曾发生误判的海外/共享云服务
            "m.hotmail.com",
            "openaiassets.z19.web.core.windows.net",
            "login.microsoftonline.com",
            "login.live.com",
            "unreviewed-tenant.windows.net",
            "api.revenuecat.com",
            "o33249.ingest.us.sentry.io",
            "www.nsloon.com",
            # 出海与海外分支/海外云
            "trip.com",
            "cloudsigma.com",
            "cncbinternational.com",
            "didiglobal.com",
            "tracker.didiglobal.com",
            "website.didiglobal.com",
            # 精确主机子域负例 (必须保持隔离，不因父域直连误伤)
            "sub.guzzoni.smoot.apple.com",
            "probe.pancake.apple.com",
            "probe.tr.iadsdk.apple.com",
            # 正则分类冲突暂缓域及 probe 子域 (必须保持隔离为 FINAL)
            "u17i.com",
            "probe.u17i.com",
            "u17t.com",
            "probe.u17t.com",
            "uuu9.com",
            "probe.uuu9.com",
            "z28j.com",
            "probe.z28j.com",
            # 暂缓共享云/平台家族及端点 (必须保持隔离为 FINAL)
            "tencentyun.com",
            "hkccr.ccs.tencentyun.com",
            "unknown.tencentyun.com",
            "aliyun-iot-share.com",
            "probe.aliyun-iot-share.com",
        ]

        def assert_domestic_isolation(candidate_rules):
            for target in critical_negative_targets:
                forbidden_hits = [m for m in simulate_hit.match_target(target, candidate_rules)
                                  if m["ruleset"] in domestic_rulesets]
                self.assertEqual(forbidden_hits, [], f"Forbidden domestic match for {target}: {forbidden_hits}")

        assert_domestic_isolation(rules)

        # 3. 故障注入变异测试：注入真实误判父域 (windows.net / hotmail.com / trip.com / didiglobal.com / tencentyun.com) 必须触发断言失败
        for mutant_domain in ["windows.net", "hotmail.com", "trip.com", "didiglobal.com", "tencentyun.com", "aliyun-iot-share.com"]:
            mutant_rules = [("China-Direct.lsr", [("DOMAIN-SUFFIX", mutant_domain, f"DOMAIN-SUFFIX,{mutant_domain}", 1)])]
            with self.assertRaises(AssertionError, msg=f"Mutation fault injection failed to trigger for {mutant_domain}"):
                assert_domestic_isolation(mutant_rules)

        # 4. check_conflicts --strict 对真实 baseline 验收
        import check_conflicts
        ok, errors, _ = check_conflicts.check_conflicts(strict=True)
        self.assertTrue(ok, f"check_conflicts --strict failed on real baseline: {errors}")

        # 5. 真实 strict 夹具变异测试：夹具设置完全一致的正确 hash 和 count，仍因 Boundary/Collision 严格拒绝
        with open(os.path.join(BASE_DIR, "shared_domains.yml"), "r", encoding="utf-8") as f:
            spec_base = yaml.safe_load(f)

        fixture_cases = [
            ("safe.example.test", True),
            ("windows.net", False),
            ("hotmail.com", False),
            ("trip.com", False),
            ("tencentyun.com", False),
            ("aliyun-iot-share.com", False),
        ]
        for domain, expected_ok in fixture_cases:
            rule_text = f"DOMAIN-SUFFIX,{domain}\n"
            f_list = os.path.join(TEST_TMP_DIR, f"guard_{domain}.list")
            with open(f_list, "w", encoding="utf-8") as f:
                f.write(rule_text)
            f_hash = hashlib.sha256(rule_text.encode("utf-8")).hexdigest()

            spec_case = copy.deepcopy(spec_base)
            spec_case["china_baseline_guard"]["baseline_file"] = f_list
            spec_case["china_baseline_guard"]["pinned_body_sha256"] = f_hash
            spec_case["china_baseline_guard"]["expected_rule_count"] = 1

            f_yml = os.path.join(TEST_TMP_DIR, f"guard_{domain}.yml")
            with open(f_yml, "w", encoding="utf-8") as f:
                yaml.dump(spec_case, f)

            c_ok, c_errors, _ = check_conflicts.check_conflicts(spec_path=f_yml, strict=True)
            self.assertEqual(c_ok, expected_ok, f"Unexpected check_conflicts strict result for {domain}")
            if not expected_ok:
                # 必须是因为边界或海外碰撞失败，绝对不能是因为 hash mismatch
                has_boundary_or_collision = any(("Forbidden boundary" in e or "Overseas collision" in e) for e in c_errors)
                self.assertTrue(has_boundary_or_collision, f"Expected boundary/collision error for {domain}, got: {c_errors}")
                has_hash_mismatch = any("hash mismatch" in e.lower() for e in c_errors)
                self.assertFalse(has_hash_mismatch, f"Fixture for {domain} must have matching hash, but had hash mismatch: {c_errors}")

        # 6. check_conflicts --strict 对 baseline 故障注入：缺失文件与哈希篡改
        # 变异一：缺失文件
        missing_fixture = os.path.join(TEST_TMP_DIR, "missing_baseline.yml")
        spec_mutant = copy.deepcopy(spec_base)
        spec_mutant["china_baseline_guard"]["baseline_file"] = "rules/custom/NonExistent.list"
        with open(missing_fixture, "w", encoding="utf-8") as f:
            yaml.dump(spec_mutant, f)
        ok_m, errors_m, _ = check_conflicts.check_conflicts(spec_path=missing_fixture, strict=True)
        self.assertFalse(ok_m, "check_conflicts must fail when baseline file is missing")

        # 变异二：哈希篡改
        hash_fixture = os.path.join(TEST_TMP_DIR, "bad_hash_baseline.yml")
        spec_mutant2 = copy.deepcopy(spec_base)
        spec_mutant2["china_baseline_guard"]["pinned_body_sha256"] = "0000000000000000000000000000000000000000000000000000000000000000"
        with open(hash_fixture, "w", encoding="utf-8") as f:
            yaml.dump(spec_mutant2, f)
        ok_h, errors_h, _ = check_conflicts.check_conflicts(spec_path=hash_fixture, strict=True)
        self.assertFalse(ok_h, "check_conflicts must fail when baseline body hash is mismatched")

    def test_53_doh_migration_and_guard_boundaries(self):
        """Verify encrypted DNS, approved exact Apple hosts, source/dist parity, and transport/boundary mutation guards."""
        import check_conflicts
        plugin_src_path = os.path.join(BASE_DIR, "plugins", "Loon-China-DNS.lpx")
        plugin_dist_path = os.path.join(DIST_DIR, "plugins", "Loon-China-DNS.lpx")

        # 1. 真实 source 与 dist 存在且 100% 字节一致
        self.assertTrue(os.path.isfile(plugin_src_path), "Plugin source must exist")
        self.assertTrue(os.path.isfile(plugin_dist_path), "Plugin dist must exist")
        with open(plugin_src_path, "rb") as f:
            src_bytes = f.read()
        with open(plugin_dist_path, "rb") as f:
            dist_bytes = f.read()
        self.assertEqual(src_bytes, dist_bytes, "Plugin source and dist must have identical bytes")

        # 2. 条目强检：至少 122 条 Host 映射且无重复，全部目标为 server:https://223.5.5.5/dns-query，无明文 UDP/HTTP
        entries = check_conflicts.load_dns_plugin_entries(plugin_src_path)
        self.assertGreaterEqual(len(entries), 122, f"Expected at least 122 Host entries in plugin, got {len(entries)}")
        host_keys = [e["left"] for e in entries]
        self.assertEqual(len(host_keys), len(set(host_keys)), f"Duplicate host entries detected in plugin: {len(host_keys)} vs {len(set(host_keys))}")
        for e in entries:
            self.assertIsNone(e["error"], f"Plugin contains malformed line: {e}")
            self.assertEqual(e["right"], "server:https://223.5.5.5/dns-query", f"Host {e['left']} must map to Ali DoH, got {e['right']}")

        # 3. 集合保全：原 120 条左侧模式全量保留，包含已批准 Apple 精确主机
        current_hosts = {e["left"] for e in entries}
        self.assertIn("apps.apple.com", current_hosts)
        self.assertIn("amp-api-edge.apps.apple.com", current_hosts)
        self.assertIn("amp-api.apps.apple.com", current_hosts)
        self.assertIn("amp-api-search-edge.apps.apple.com", current_hosts)
        self.assertIn("*.cn", current_hosts)
        self.assertIn("*.mzstatic.com", current_hosts)
        self.assertIn("guzzoni.smoot.apple.com", current_hosts)
        self.assertIn("pancake.apple.com", current_hosts)
        self.assertIn("tr.iadsdk.apple.com", current_hosts)
        for i in range(1, 6):
            self.assertIn(f"cl{i}.apple.com", current_hosts)

        # 严禁通配符及泛域名映射
        self.assertNotIn("*.apps.apple.com", current_hosts)
        self.assertNotIn("*.amp-api-edge.apps.apple.com", current_hosts)
        self.assertNotIn("*.amp-api.apps.apple.com", current_hosts)
        self.assertNotIn("*.amp-api-search-edge.apps.apple.com", current_hosts)
        self.assertNotIn("*.apple.com", current_hosts)
        self.assertNotIn("apple.com", current_hosts)
        self.assertNotIn("*.itunes.apple.com", current_hosts)
        self.assertNotIn("itunes.apple.com", current_hosts)

        # 4. 真实 check_conflicts --strict 必须 100% 通过
        ok_real, err_real, warn_real = check_conflicts.check_conflicts(strict=True)
        self.assertTrue(ok_real, f"Real check_conflicts --strict must pass, got errors: {err_real}")

        # 5. shared_domains.yml 中的 allowed_exact_domestic_dns_hosts 必须包含已批准旧集及本批 2 项
        with open(check_conflicts.SPEC_PATH, "r", encoding="utf-8") as sf:
            spec_data = yaml.safe_load(sf)
        apple_exact_allowed = set(spec_data["ecosystems"]["apple"]["allowed_exact_domestic_dns_hosts"])
        expected_approved_apple_hosts = {
            "cl1.apple.com", "cl2.apple.com", "cl3.apple.com", "cl4.apple.com", "cl5.apple.com",
            "pancake.apple.com", "tr.iadsdk.apple.com", "guzzoni.smoot.apple.com",
            "apps.apple.com", "amp-api-edge.apps.apple.com",
            "amp-api.apps.apple.com", "amp-api-search-edge.apps.apple.com"
        }
        for eh in expected_approved_apple_hosts:
            self.assertIn(eh, apple_exact_allowed, f"Approved Apple exact host '{eh}' must be in allowed_exact_domestic_dns_hosts")

        # 6. 右侧变异与传输层强检：拒绝 UDP、HTTP、未批准 DoH、Userinfo、端口、参数、Fragment、语法错误
        doh_mutations = [
            ("udp", "[Host]\napps.apple.com = server:223.5.5.5\n", "Plaintext UDP or unsupported DNS transport forbidden"),
            ("http", "[Host]\napps.apple.com = server:http://223.5.5.5/dns-query\n", "Plaintext HTTP DNS forbidden"),
            ("untrusted_doh", "[Host]\napps.apple.com = server:https://1.1.1.1/dns-query\n", "Untrusted domestic DNS endpoint"),
            ("foreign_resolver", "[Host]\napps.apple.com = server:https://8.8.8.8/dns-query\n", "Untrusted domestic DNS endpoint"),
            ("userinfo", "[Host]\napps.apple.com = server:https://user:pass@223.5.5.5/dns-query\n", "Userinfo forbidden"),
            ("port", "[Host]\napps.apple.com = server:https://223.5.5.5:443/dns-query\n", "Explicit port forbidden"),
            ("invalid_port", "[Host]\napps.apple.com = server:https://223.5.5.5:not-a-port/dns-query\n", "Invalid URL structure"),
            ("query_params", "[Host]\napps.apple.com = server:https://223.5.5.5/dns-query?client=1\n", "Query parameters forbidden"),
            ("fragment", "[Host]\napps.apple.com = server:https://223.5.5.5/dns-query#tag\n", "Fragment forbidden"),
            ("malformed", "[Host]\napps.apple.com\n", "Malformed line without '=' delimiter"),
        ]
        for m_name, m_content, expected_err in doh_mutations:
            with self.subTest(mutation=m_name):
                f_path = os.path.join(TEST_TMP_DIR, f"doh_mutant_{m_name}.lpx")
                with open(f_path, "w", encoding="utf-8") as f:
                    f.write(m_content)
                ok_m, err_m, _ = check_conflicts.check_conflicts(dns_path=f_path, strict=True)
                self.assertFalse(ok_m, f"Mutation {m_name} must fail check_conflicts")
                self.assertTrue(any(expected_err in e for e in err_m), f"Mutation {m_name} expected '{expected_err}', got: {err_m}")

        # 7. 左侧守卫变异强检：新精确主机的子域、泛域名及海外独占域注入全部被拒
        left_mutations = [
            ("apps_subdomain", "probe.apps.apple.com", False),
            ("apps_wildcard", "*.apps.apple.com", False),
            ("amp_edge_subdomain", "sub.amp-api-edge.apps.apple.com", False),
            ("amp_edge_wildcard", "*.amp-api-edge.apps.apple.com", False),
            ("amp_api_subdomain", "probe.amp-api.apps.apple.com", False),
            ("amp_api_wildcard", "*.amp-api.apps.apple.com", False),
            ("amp_search_edge_subdomain", "probe.amp-api-search-edge.apps.apple.com", False),
            ("amp_search_edge_wildcard", "*.amp-api-search-edge.apps.apple.com", False),
            ("apple_root", "apple.com", False),
            ("apple_wildcard", "*.apple.com", False),
            ("itunes_root", "itunes.apple.com", False),
            ("itunes_wildcard", "*.itunes.apple.com", False),
            ("gsa_auth", "gsa.apple.com", False),
            ("gsa_gpk_auth", "gsa-gpk.apple.com", False),
            ("overseas_google", "*.google.com", False),
            ("overseas_twitter", "twitter.com", False),
            ("overseas_tiktok", "*.tiktok.com", False),
            # 正例放行
            ("apps_exact", "apps.apple.com", True),
            ("amp_edge_exact", "amp-api-edge.apps.apple.com", True),
            ("amp_api_exact", "amp-api.apps.apple.com", True),
            ("amp_search_edge_exact", "amp-api-search-edge.apps.apple.com", True),
        ]
        for l_name, l_pattern, expected_ok in left_mutations:
            with self.subTest(left_guard=l_name):
                f_path = os.path.join(TEST_TMP_DIR, f"left_mutant_{l_name}.lpx")
                with open(f_path, "w", encoding="utf-8") as f:
                    f.write(f"[Host]\n{l_pattern} = server:https://223.5.5.5/dns-query\n")
                ok_l, err_l, _ = check_conflicts.check_conflicts(dns_path=f_path, strict=True)
                self.assertEqual(ok_l, expected_ok, f"Left pattern {l_pattern} expected {expected_ok}, got {ok_l} (errors: {err_l})")

    def test_54_ai_overseas_official_endpoints_and_boundaries(self):
        """Verify 7 approved AI endpoints in AI-Overseas.lsr, exact-host vs subdomain isolation, negative boundaries, memory mutations, and strategy neutrality."""
        import simulate_hit
        rules = simulate_hit.load_dist_rules()

        # 1. 正向首命中验证：7 条代表性主机必须首命中 AI-Overseas.lsr
        positive_targets = [
            # Claude 官方登录、平台与内容
            ("claude.com", "AI-Overseas.lsr"),
            ("platform.claude.com", "AI-Overseas.lsr"),
            ("bridge.claudeusercontent.com", "AI-Overseas.lsr"),
            ("frame.claudeusercontent.com", "AI-Overseas.lsr"),
            ("interactive.claudemcpcontent.com", "AI-Overseas.lsr"),
            # OpenAI 专属白名单端点
            ("oaistatsig.com", "AI-Overseas.lsr"),
            ("api.oaistatsig.com", "AI-Overseas.lsr"),
            ("cdn.openaimerge.com", "AI-Overseas.lsr"),
            # Google AI 专用代码与助手 API
            ("daily-cloudcode-pa.googleapis.com", "AI-Overseas.lsr"),
            ("cloudaicompanion.googleapis.com", "AI-Overseas.lsr"),
        ]
        for host, expected_ruleset in positive_targets:
            m = simulate_hit.match_target(host, rules)
            self.assertTrue(len(m) > 0, f"Expected match for positive host '{host}'")
            self.assertEqual(m[0]["ruleset"], expected_ruleset,
                             f"Host '{host}' must first-hit {expected_ruleset}, got {m[0]['ruleset']}")

        # 2. 负向边界强隔离：精确主机不扩到子域/根域，后缀不扩到伪同名、第三方根域及共享基础设施
        negative_forbidden_in_ai = [
            # 精确主机子域与根域（严禁命中 AI-Overseas）
            "sub.cdn.openaimerge.com",
            "openaimerge.com",
            "probe.daily-cloudcode-pa.googleapis.com",
            "probe.cloudaicompanion.googleapis.com",
            # 伪同名与类似域名（严禁被后缀规则贪婪命中）
            "notclaude.com",
            "fakeclaude.com",
            "fakeclaudeusercontent.com",
            "myclaudemcpcontent.com",
            # 第三方共享服务根域（OpenAI statsig 严禁扩大至 Statsig 官方根域）
            "statsig.com",
            "api.statsig.com",
            # 共享认证、分析、支付与平台（严禁并入 AI-Overseas）
            "accounts.google.com",
            "sentry.io",
            "api.revenuecat.com",
            "challenges.cloudflare.com",
            # 暂缓域与未放行泛域（严禁并入 AI-Overseas）
            "openaiassets.z19.web.core.windows.net",
            "windows.net",
            "core.windows.net",
            "googleapis.com",
            "google.com",
        ]
        for host in negative_forbidden_in_ai:
            m = simulate_hit.match_target(host, rules)
            ai_hits = [hit for hit in m if hit["ruleset"] == "AI-Overseas.lsr"]
            self.assertEqual(ai_hits, [], f"Forbidden AI-Overseas match for '{host}': {ai_hits}")

        # 3. 内存扩大匹配变异（Fault Injection）：在内存中篡改规则使匹配扩大，确认负例断言必须有效捕获
        # 变异一：将 cdn.openaimerge.com 扩大为 DOMAIN-SUFFIX,openaimerge.com
        mutant_rules_broad_merge = []
        for rs_name, r_list in rules:
            if rs_name == "AI-Overseas.lsr":
                mutant_rules_broad_merge.append((rs_name, list(r_list) + [("DOMAIN-SUFFIX", "openaimerge.com", "DOMAIN-SUFFIX,openaimerge.com", 999)]))
            else:
                mutant_rules_broad_merge.append((rs_name, r_list))
        m_mutant1 = simulate_hit.match_target("openaimerge.com", mutant_rules_broad_merge)
        self.assertTrue(any(hit["ruleset"] == "AI-Overseas.lsr" for hit in m_mutant1),
                        "Mutant broadening must be detectable by negative target 'openaimerge.com'")

        # 变异二：将 oaistatsig.com 扩大为 DOMAIN-SUFFIX,statsig.com
        mutant_rules_statsig = []
        for rs_name, r_list in rules:
            if rs_name == "AI-Overseas.lsr":
                mutant_rules_statsig.append((rs_name, list(r_list) + [("DOMAIN-SUFFIX", "statsig.com", "DOMAIN-SUFFIX,statsig.com", 999)]))
            else:
                mutant_rules_statsig.append((rs_name, r_list))
        m_mutant2 = simulate_hit.match_target("statsig.com", mutant_rules_statsig)
        self.assertTrue(any(hit["ruleset"] == "AI-Overseas.lsr" for hit in m_mutant2),
                        "Mutant statsig injection must be detectable by negative target 'statsig.com'")

        # 变异三：将 windows.net 注入 AI-Overseas.lsr
        mutant_rules_win = []
        for rs_name, r_list in rules:
            if rs_name == "AI-Overseas.lsr":
                mutant_rules_win.append((rs_name, list(r_list) + [("DOMAIN-SUFFIX", "windows.net", "DOMAIN-SUFFIX,windows.net", 999)]))
            else:
                mutant_rules_win.append((rs_name, r_list))
        m_mutant3 = simulate_hit.match_target("openaiassets.z19.web.core.windows.net", mutant_rules_win)
        self.assertTrue(any(hit["ruleset"] == "AI-Overseas.lsr" for hit in m_mutant3),
                        "Mutant windows.net injection must be detectable by negative target")

        # 4. 策略中立保证强检：dist/AI-Overseas.lsr 严禁包含任何策略绑定（DIRECT, PROXY, REJECT, US, All 等）
        ai_lsr_path = os.path.join(DIST_DIR, "AI-Overseas.lsr")
        self.assertTrue(os.path.isfile(ai_lsr_path), "dist/AI-Overseas.lsr must exist")
        with open(ai_lsr_path, "r", encoding="utf-8") as f:
            for line_no, raw_line in enumerate(f, 1):
                line = raw_line.strip()
                if not line or line.startswith("#"):
                    continue
                parts = [p.strip() for p in line.split(",")]
                self.assertIn(parts[0], ("DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD", "IP-CIDR", "IP-CIDR6", "USER-AGENT", "IP-ASN", "GEOIP"),
                              f"Line {line_no} has invalid rule type: {line}")
                self.assertLessEqual(len(parts), 2,
                                     f"Line {line_no} violates strategy neutrality by specifying extra policy/argument: '{line}'")

    def test_55_china_dns_media_subdomains_and_negative_boundaries(self):
        """Verify reviewed ByteDance/news media DoH patterns in Loon-China-DNS.lpx, source/dist parity, pattern matching, overseas/Apple isolation, and mutant boundary rejection."""
        import check_conflicts
        plugin_src_path = os.path.join(BASE_DIR, "plugins", "Loon-China-DNS.lpx")
        plugin_dist_path = os.path.join(DIST_DIR, "plugins", "Loon-China-DNS.lpx")

        # 1. 源与发布插件一致性及无重复守卫（允许后续经审核增补）
        self.assertTrue(os.path.isfile(plugin_src_path))
        self.assertTrue(os.path.isfile(plugin_dist_path))
        with open(plugin_src_path, "rb") as f:
            src_bytes = f.read()
        with open(plugin_dist_path, "rb") as f:
            dist_bytes = f.read()
        self.assertEqual(src_bytes, dist_bytes, "DNS plugin source and dist must be 100% byte identical")

        entries = check_conflicts.load_dns_plugin_entries(plugin_src_path)
        self.assertEqual(len(entries), len({e["left"] for e in entries}), "DNS mappings must not repeat a Host pattern")

        # 2. 检查媒体分发模式及其 DoH 服务器
        expected_media_patterns = [
            "*.douyinpic.com",
            "*.douyinstatic.com",
            "*.douyinvod.com",
            "*.idouyinvod.com",
            "*.douyinliving.com",
            "*.toutiaoimg.com",
            "*.toutiaovod.com",
            "*.pstatp.com",
        ]
        hosts_map = {e["left"]: e["right"] for e in entries}
        for pattern in expected_media_patterns:
            self.assertIn(pattern, hosts_map, f"Missing pattern {pattern} in Loon-China-DNS.lpx")
            self.assertEqual(hosts_map[pattern], "server:https://223.5.5.5/dns-query",
                             f"Pattern {pattern} must point to Ali DoH, got {hosts_map[pattern]}")

        # 3. 实际 Host 模式匹配测试：代表性媒体子域必须正向匹配对应模式
        plugin_hosts = check_conflicts.load_dns_plugin_hosts(plugin_src_path, preserve_patterns=True)
        sample_positive_hosts = [
            ("p1.douyinpic.com", "*.douyinpic.com"),
            ("sf1-cdn-tos.douyinstatic.com", "*.douyinstatic.com"),
            ("v1-cold.douyinvod.com", "*.douyinvod.com"),
            ("v3.idouyinvod.com", "*.idouyinvod.com"),
            ("sample.free-lbv3.idouyinvod.com", "*.idouyinvod.com"),
            ("pull-flv-l3.douyinliving.com", "*.douyinliving.com"),
            ("p3-tt.toutiaoimg.com", "*.toutiaoimg.com"),
            ("v3.toutiaovod.com", "*.toutiaovod.com"),
            ("sf3-ttcdn-tos.pstatp.com", "*.pstatp.com"),
        ]
        for host, pattern in sample_positive_hosts:
            matched = [p for p in plugin_hosts if p.startswith("*.") and (host.endswith(p[1:]) or host == p[2:])]
            self.assertIn(pattern, matched, f"Host {host} failed to match expected pattern {pattern}")

        # 4. 负向隔离：海外服务、Apple 专属域及共享域严禁命中这些模式
        isolated_targets = [
            "google.com",
            "twitter.com",
            "tiktok.com",
            "byteimg.com",
            "ibytedtos.com",
            "apple.com",
            "apps.apple.com",
            "icloud.com",
        ]
        for target in isolated_targets:
            for p in expected_media_patterns:
                matched_suffix = target.endswith(p[1:]) or target == p[2:]
                self.assertFalse(matched_suffix, f"Target {target} illegally matched newly added pattern {p}")

        # 5. 夹具变异测试：使用 *.com 扩大匹配变异验证负例敏感性（严禁通配顶级域）
        com_mutant_fixture = os.path.join(TEST_TMP_DIR, "dns_mutant_com.lpx")
        with open(com_mutant_fixture, "w", encoding="utf-8") as f:
            f.write("[Host]\n*.com = server:https://223.5.5.5/dns-query\n")
        ok_mutant, err_mutant, _ = check_conflicts.check_conflicts(dns_path=com_mutant_fixture, strict=True)
        self.assertFalse(ok_mutant, "Broad mutant '*.com' must fail check_conflicts!")
        self.assertTrue(any("Red line violation" in e or "illegally routed" in e for e in err_mutant),
                        f"Expected red line violation error for mutant '*.com', got: {err_mutant}")

    def test_56_apple_init_ess_exact_classification_and_isolation(self):
        """Exercise exact-host classification, widening mutations, and static DNS exclusion."""
        import fnmatch
        import check_conflicts

        rules = simulate_hit.load_dist_rules()
        host = "init.ess.apple.com"
        hits = simulate_hit.match_target(host, rules)
        self.assertTrue(hits, f"Expected an exact classification for {host}")
        self.assertEqual(
            (hits[0]["ruleset"], hits[0]["type"], hits[0]["value"], hits[0]["rule"]),
            ("Apple-Direct.lsr", "DOMAIN", host, f"DOMAIN,{host}"),
        )

        negative_targets = [
            "probe.init.ess.apple.com", "ess.apple.com",
            "init.ess.apple.com.evil.example", "gsas.apple.com",
            "kt-prod.ess.apple.com",
        ]
        domestic_sets = {"Apple-Direct.lsr", "China-Direct.lsr", "AI-China-Direct.lsr"}

        def assert_isolated(candidate_rules):
            for target in negative_targets:
                domestic_hits = [
                    h for h in simulate_hit.match_target(target, candidate_rules)
                    if h["ruleset"] in domestic_sets
                ]
                self.assertEqual(domestic_hits, [], f"Unexpected domestic match for {target}")

        assert_isolated(rules)
        # The same negative assertion must fail when the exact rule is widened.
        for widened_host in (host, "ess.apple.com"):
            mutant = []
            for name, entries in rules:
                if name == "Apple-Direct.lsr":
                    entries = [
                        ("DOMAIN-SUFFIX", widened_host, f"DOMAIN-SUFFIX,{widened_host}", line)
                        if kind == "DOMAIN" and value == host else (kind, value, raw, line)
                        for kind, value, raw, line in entries
                    ]
                mutant.append((name, entries))
            with self.subTest(widened_host=widened_host), self.assertRaises(AssertionError):
                assert_isolated(mutant)

        # Static exact/wildcard DNS exclusions; this does not simulate phone DNS.
        dns_path = os.path.join(BASE_DIR, "plugins", "Loon-China-DNS.lpx")
        patterns = check_conflicts.load_dns_plugin_hosts(dns_path, preserve_patterns=True)
        for target in (host, "gsas.apple.com", "kt-prod.ess.apple.com"):
            matches = [p for p in patterns if fnmatch.fnmatchcase(target, p)]
            self.assertEqual(matches, [], f"Unexpected domestic DNS pattern for {target}")

    def test_57_china_geoip_cidr_overlap_exclusions(self):
        """Keep existing Alibaba CIDRs covered while rejecting unreviewed overlaps."""
        reviewed = {
            "IP-CIDR,14.1.112.0/22,no-resolve",
            "IP-CIDR,161.117.0.0/16,no-resolve",
            "IP-CIDR,205.204.96.0/19,no-resolve",
            "IP-CIDR,47.240.0.0/14,no-resolve",
            "IP-CIDR,47.254.0.0/16,no-resolve",
            "IP-CIDR,47.52.0.0/16,no-resolve",
            "IP-CIDR,47.74.0.0/15,no-resolve",
        }
        production = build.load_sources(SOURCES_FILE)
        alibaba = next(s for s in production["rulesets"]["China-Direct"]["sources"]
                       if s["name"] == "Alibaba")
        china_ips = next(s for s in production["rulesets"]["China-GeoIP"]["sources"]
                         if s["name"] == "ChinaIPs")
        cfg = {"rulesets": {
            "China-Direct": {"sources": [copy.deepcopy(alibaba)]},
            "China-GeoIP": {"sources": [copy.deepcopy(china_ips)]},
        }}
        control = "IP-CIDR,192.0.2.0/24,no-resolve"
        fixtures = {
            alibaba["url"]: "\n".join(sorted(reviewed)),
            china_ips["url"]: "\n".join(sorted(reviewed | {control})),
        }
        with tempfile.TemporaryDirectory(prefix="test_geoip_overlap_", dir=TEST_TMP_DIR) as tmp:
            t_sources = os.path.join(tmp, "sources.yml")
            t_dist = os.path.join(tmp, "dist")
            t_lock = os.path.join(tmp, "lock.json")

            def run_config(config):
                with open(t_sources, "w", encoding="utf-8") as f:
                    yaml.safe_dump(config, f, sort_keys=False)
                return build.build_rulesets(sources_file=t_sources, dist_dir=t_dist,
                                            lock_file=t_lock, allow_new_baseline=True)

            def snapshot():
                paths = [os.path.join(root, name)
                         for root, _, names in os.walk(t_dist) for name in names] + [t_lock]
                contents = {}
                for path in paths:
                    with open(path, "rb") as f:
                        contents[path] = f.read()
                return contents

            with patch.object(build, "BASE_DIR", tmp), \
                 patch.object(build, "DIST_DIAGNOSTICS_DIR", os.path.join(t_dist, "diagnostics")), \
                 patch.object(build, "fetch_upstream_strict",
                              side_effect=lambda url, **kwargs: (fixtures[url], False)):
                result = run_config(cfg)
                self.assertEqual(result["rulesets"]["China-Direct.lsr"]["total_rules"], len(reviewed))
                self.assertEqual(result["rulesets"]["China-GeoIP.lsr"]["total_rules"], 1)
                with open(os.path.join(t_dist, "China-Direct.lsr"), encoding="utf-8") as f:
                    direct = set(f.read().splitlines())
                with open(os.path.join(t_dist, "China-GeoIP.lsr"), encoding="utf-8") as f:
                    geoip = set(f.read().splitlines())
                self.assertTrue(reviewed <= direct)
                self.assertFalse(reviewed & geoip)
                self.assertIn(control, geoip)
                before = snapshot()

                # Removing any reviewed exclusion must trip the original fatal gate.
                for rule in sorted(reviewed):
                    mutant = copy.deepcopy(cfg)
                    mutant["rulesets"]["China-GeoIP"]["sources"][0]["filter_excluded"].remove(rule)
                    with self.subTest(rule=rule), self.assertRaisesRegex(ValueError, "FATAL CONFLICT"):
                        run_config(mutant)
                    self.assertEqual(snapshot(), before, "Rejected build changed the previous release")

                # Future overlaps remain blocked; this is not a blanket exception.
                fixtures[alibaba["url"]] += "\n" + control
                with self.assertRaisesRegex(ValueError, "FATAL CONFLICT"):
                    run_config(cfg)
                self.assertEqual(snapshot(), before)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(TEST_TMP_DIR, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
