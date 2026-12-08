plugins {
    id("com.android.application") version "8.12.0"
    id("org.jetbrains.kotlin.android") version "2.1.20"
}

kotlin {
    compilerOptions.jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_1_8)
}

android {
    namespace = "org.fidetype.ime"
    compileSdk = 34
    sourceSets.getByName("test").java.srcDir("src/editorTest/java")
    sourceSets.getByName("androidTest").java.srcDir("src/editorTest/java")
    testOptions.unitTests.isIncludeAndroidResources = true
    defaultConfig {
        applicationId = "org.fidetype.ime"
        minSdk = 24
        targetSdk = 34
        versionCode = 1
        versionName = "1"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }
}

dependencies {
    implementation("com.google.code.gson:gson:2.11.0")
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.robolectric:robolectric:4.14.1")
    androidTestImplementation("androidx.test:runner:1.6.2")
    androidTestImplementation("androidx.test.ext:junit:1.2.1")
}
