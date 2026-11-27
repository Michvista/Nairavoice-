# kotlinx.serialization keeps generated serializers.
-keepattributes *Annotation*, InnerClasses
-keepclassmembers class app.nairavoice.data.** {
    *** Companion;
    kotlinx.serialization.KSerializer serializer(...);
}
-keep,includedescriptorclasses class app.nairavoice.data.**$$serializer { *; }
# TFLite
-keep class org.tensorflow.lite.** { *; }
-dontwarn org.tensorflow.lite.**
