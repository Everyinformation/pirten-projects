package com.example.minibrowser

import android.app.AlertDialog
import android.os.Bundle
import android.view.inputmethod.EditorInfo
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.EditText
import java.net.URLEncoder

class MainActivity : android.app.Activity() {
    private lateinit var web: WebView
    private lateinit var address: EditText
    private var desktopUserAgent = false
    override fun onCreate(state: Bundle?) {
        super.onCreate(state); setContentView(R.layout.activity_main)
        web = findViewById(R.id.web); address = findViewById(R.id.address)
        configureWebView(); findViewById<android.view.View>(R.id.go).setOnClickListener { navigate() }
        address.setOnEditorActionListener { _, action, _ -> if (action == EditorInfo.IME_ACTION_GO) { navigate(); true } else false }
        findViewById<android.view.View>(R.id.settings).setOnClickListener { showSettings() }
        if (state == null) navigateTo("about:blank") else web.restoreState(state)
        web.webViewClient = object : WebViewClient() { override fun onPageFinished(view: WebView?, url: String?) { address.setText(url ?: "") } }
    }
    private fun configureWebView() { web.settings.javaScriptEnabled = false; web.settings.domStorageEnabled = false }
    private fun navigate() { val raw = address.text.toString().trim(); if (raw.isEmpty()) return; val target = if (raw.contains(" ")) "https://www.google.com/search?q=" + URLEncoder.encode(raw, "UTF-8") else if (raw.contains("://")) raw else "https://$raw"; navigateTo(target) }
    private fun navigateTo(url: String) { web.loadUrl(url) }
    private fun showSettings() { val labels = arrayOf("Enable JavaScript", "Use desktop user agent"); val checked = booleanArrayOf(web.settings.javaScriptEnabled, desktopUserAgent); AlertDialog.Builder(this).setTitle("Settings").setMultiChoiceItems(labels, checked) { _, which, value -> if (which == 0) web.settings.javaScriptEnabled = value else { desktopUserAgent = value; web.settings.userAgentString = if (value) WebSettings.getDefaultUserAgent(this) + " MiniBrowserDesktop" else WebSettings.getDefaultUserAgent(this) } }.setPositiveButton("Done", null).show() }
    override fun onBackPressed() { if (web.canGoBack()) web.goBack() else super.onBackPressed() }
    override fun onSaveInstanceState(out: Bundle) { web.saveState(out); super.onSaveInstanceState(out) }
}
