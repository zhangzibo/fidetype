plugins {
    id("com.android.application") version "8.12.0"
    id("org.jetbrains.kotlin.android") version "2.1.20"
}

kotlin {
    compilerOptions.jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_1_8)
}

val targetAbi = providers.gradleProperty("fidetypeAbi").orElse("arm64-v8a").get()
require(targetAbi in setOf("arm64-v8a", "x86_64")) { "Unsupported Fidetype ABI: $targetAbi" }
val nativeDirectory = file(providers.gradleProperty("fidetypeJniLibs").orElse("src/main/jniLibs").get())
val checkNativeCore by tasks.registering {
    doLast {
        require(nativeDirectory.resolve("$targetAbi/libfidetype_c.so").isFile) {
            "Supply the $targetAbi Fidetype library under -PfidetypeJniLibs. See the IME README."
        }
    }
}

android {
    namespace = "org.fidetype.ime"
    compileSdk = 34
    sourceSets.getByName("main").java.srcDir("../src")
    sourceSets.getByName("main").jniLibs.setSrcDirs(listOf(nativeDirectory))
    sourceSets.getByName("test").java.srcDir("src/editorTest/java")
    sourceSets.getByName("androidTest").java.srcDir("src/editorTest/java")
    testOptions.unitTests.isIncludeAndroidResources = true
    defaultConfig {
        applicationId = "org.fidetype.ime"
        minSdk = 24
        targetSdk = 34
        versionCode = 1
        versionName = "1"
        ndk.abiFilters.add(targetAbi)
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }
}

tasks.configureEach {
    if (name.startsWith("merge") && name.endsWith("NativeLibs")) dependsOn(checkNativeCore)
}

dependencies {
    // Android loads the AAR's dispatch library. Host tests need the desktop dispatcher.
    val localJna = providers.gradleProperty("fidetypeJnaDir").orNull
    if (localJna == null) {
        implementation("net.java.dev.jna:jna:5.17.0@aar")
        testRuntimeOnly("net.java.dev.jna:jna:5.17.0@jar")
    } else {
        implementation(files(file(localJna).resolve("jna-5.17.0.aar")))
        testRuntimeOnly(files(file(localJna).resolve("jna-5.17.0.jar")))
    }
    implementation("com.google.code.gson:gson:2.11.0")
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.robolectric:robolectric:4.14.1")
    androidTestImplementation("androidx.test:runner:1.6.2")
    androidTestImplementation("androidx.test.ext:junit:1.2.1")
}
