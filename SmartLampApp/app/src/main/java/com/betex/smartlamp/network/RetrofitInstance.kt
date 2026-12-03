package com.betex.smartlamp.network

import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import okhttp3.ConnectionPool
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import java.util.concurrent.TimeUnit

object RetrofitInstance {
    private var retrofit: Retrofit? = null
    private var currentUrl: String? = null
    private var currentToken: String? = null

    fun getApi(baseUrl: String, apiToken: String): LampApi {
        // Ensure URL ends with /
        val validUrl = if (baseUrl.endsWith("/")) baseUrl else "$baseUrl/"
        
        if (retrofit == null || currentUrl != validUrl || currentToken != apiToken) {
            currentUrl = validUrl
            currentToken = apiToken
            
            val logging = HttpLoggingInterceptor()
            logging.level = HttpLoggingInterceptor.Level.BODY
            logging.redactHeader("Authorization")
            
            val client = OkHttpClient.Builder()
                .addInterceptor(logging)
                .addInterceptor { chain ->
                    val authenticatedRequest = chain.request().newBuilder()
                        .header("Authorization", "Bearer $apiToken")
                        .build()
                    chain.proceed(authenticatedRequest)
                }
                .connectTimeout(10, TimeUnit.SECONDS)
                .readTimeout(10, TimeUnit.SECONDS)
                // The PC's Python API server closes every connection after one
                // response (no HTTP keep-alive). Without this, OkHttp pools and
                // reuses connections anyway, racing the server's close and
                // surfacing as "unexpected end of stream".
                .connectionPool(ConnectionPool(0, 1, TimeUnit.NANOSECONDS))
                .retryOnConnectionFailure(true)
                .build()

            retrofit = Retrofit.Builder()
                .baseUrl(validUrl)
                .client(client)
                .addConverterFactory(GsonConverterFactory.create())
                .build()
        }
        return retrofit!!.create(LampApi::class.java)
    }
}
