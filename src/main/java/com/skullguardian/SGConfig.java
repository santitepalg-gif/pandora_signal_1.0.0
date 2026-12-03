package com.skullguardian;

import net.minecraftforge.common.ForgeConfigSpec;

public final class SGConfig {
    public static final ForgeConfigSpec COMMON_SPEC;
    public static final ForgeConfigSpec CLIENT_SPEC;

    // servidor (config/skullguardian-common.toml)
    public static final ForgeConfigSpec.BooleanValue PLAY_FOR_EVERYONE;
    public static final ForgeConfigSpec.BooleanValue INCLUDE_TRIGGERING_PLAYER;
    public static final ForgeConfigSpec.IntValue COOLDOWN_SECONDS;

    // cliente (config/skullguardian-client.toml)
    public static final ForgeConfigSpec.BooleanValue CLIENT_ENABLED;
    public static final ForgeConfigSpec.DoubleValue CLIENT_VOLUME;

    static {
        ForgeConfigSpec.Builder common = new ForgeConfigSpec.Builder();
        common.push("animation");
        PLAY_FOR_EVERYONE = common
                .comment("true = la animacion se reproduce a TODOS los jugadores cuando alguien pasa a espectador.",
                        "false = solo la ve el jugador que pasa a espectador.")
                .define("playForEveryone", true);
        INCLUDE_TRIGGERING_PLAYER = common
                .comment("Si tambien debe verla el jugador que se pone en espectador (solo con playForEveryone = true).")
                .define("includeTriggeringPlayer", true);
        COOLDOWN_SECONDS = common
                .comment("Segundos minimos entre dos animaciones (0 = sin limite). Evita spam si varios cambian a espectador.")
                .defineInRange("cooldownSeconds", 0, 0, 3600);
        common.pop();
        COMMON_SPEC = common.build();

        ForgeConfigSpec.Builder client = new ForgeConfigSpec.Builder();
        client.push("animation");
        CLIENT_ENABLED = client
                .comment("Desactiva esto si no quieres ver la animacion en tu pantalla.")
                .define("enabled", true);
        CLIENT_VOLUME = client
                .comment("Volumen del sonido de la animacion (0.0 - 1.0).")
                .defineInRange("volume", 1.0D, 0.0D, 1.0D);
        client.pop();
        CLIENT_SPEC = client.build();
    }

    private SGConfig() {
    }
}
