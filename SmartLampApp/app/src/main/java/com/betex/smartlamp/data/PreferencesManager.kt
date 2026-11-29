package com.betex.smartlamp.data

import android.content.Context
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

private val Context.dataStore by preferencesDataStore(name = "settings")

class PreferencesManager(private val context: Context) {
    companion object {
        val KEY_BASE_URL = stringPreferencesKey("base_url")
        val KEY_API_TOKEN = stringPreferencesKey("api_token")
        const val DEFAULT_URL = "http://192.168.15.7:8765"
    }

    val baseUrl: Flow<String> = context.dataStore.data.map { prefs ->
        prefs[KEY_BASE_URL] ?: DEFAULT_URL
    }

    val apiToken: Flow<String> = context.dataStore.data.map { prefs ->
        prefs[KEY_API_TOKEN] ?: ""
    }

    suspend fun saveBaseUrl(url: String) {
        context.dataStore.edit { prefs ->
            prefs[KEY_BASE_URL] = url
        }
    }

    suspend fun saveApiToken(token: String) {
        context.dataStore.edit { prefs ->
            prefs[KEY_API_TOKEN] = token
        }
    }
}
