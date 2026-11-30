plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
    alias(libs.plugins.ktlint)
}

// Point a build at any backend: ./gradlew assembleDebug -Pnairavoice.apiBaseUrl=https://...
val apiBaseUrl: String =
    (project.findProperty("nairavoice.apiBaseUrl") as String?) ?: "http://10.0.2.2:8000/"

android {
    namespace = "app.nairavoice"
    compileSdk = 35

    defaultConfig {
        applicationId = "app.nairavoice"
        minSdk = 26
        targetSdk = 35
        versionCode = 1
        versionName = "0.1.0"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
        buildConfigField("String", "API_BASE_URL", "\"$apiBaseUrl\"")
    }

    // Release signing comes from the environment (CI secrets). Without it the
    // release build falls back to the debug key, which is fine for a demo
    // APK but cannot be updated in place by a properly signed build later.
    val releaseKeystore = System.getenv("NV_KEYSTORE_PATH")?.let { file(it) }?.takeIf { it.exists() }
    signingConfigs {
        if (releaseKeystore != null) {
            create("release") {
                storeFile = releaseKeystore
                storePassword = System.getenv("NV_KEYSTORE_PASSWORD")
                keyAlias = System.getenv("NV_KEY_ALIAS")
                keyPassword = System.getenv("NV_KEY_PASSWORD")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            signingConfig = signingConfigs.findByName("release") ?: signingConfigs.getByName("debug")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    buildFeatures {
        compose = true
        buildConfig = true
    }
    androidResources {
        // The note model must not be compressed so TFLite can memory map it.
        noCompress += "tflite"
    }
    lint {
        abortOnError = true
        // Yoruba, Hausa, Igbo and Pidgin strings fall back to English until
        // native speakers write them. Report the gap, do not fail the build.
        warning += "MissingTranslation"
        // Dependency upgrades are a deliberate decision, not a build failure.
        informational += setOf("GradleDependency", "AndroidGradlePluginVersion")
        // Adaptive icons need the v26 folder for aapt even with minSdk 26.
        informational += "ObsoleteSdkInt"
    }
    testOptions {
        unitTests.isReturnDefaultValues = true
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.lifecycle.runtime)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.activity.compose)
    implementation(platform(libs.compose.bom))
    implementation(libs.compose.ui)
    implementation(libs.compose.foundation)
    implementation(libs.compose.material3)
    implementation(libs.coroutines.android)
    implementation(libs.serialization.json)
    implementation(libs.okhttp)
    implementation(libs.camerax.camera2)
    implementation(libs.camerax.lifecycle)
    implementation(libs.camerax.view)
    implementation(libs.litert)
    debugImplementation(libs.compose.ui.tooling)
    debugImplementation(libs.compose.ui.test.manifest)

    testImplementation(libs.junit)
    testImplementation(libs.coroutines.test)
    testImplementation(libs.okhttp.mockwebserver)

    androidTestImplementation(libs.androidx.test.ext)
    androidTestImplementation(libs.espresso.core)
    androidTestImplementation(libs.espresso.accessibility)
    androidTestImplementation(platform(libs.compose.bom))
    androidTestImplementation(libs.compose.ui.test.junit4)
}
