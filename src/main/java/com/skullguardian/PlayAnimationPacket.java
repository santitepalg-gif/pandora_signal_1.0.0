package com.skullguardian;

import com.skullguardian.client.ClientAnimation;
import net.minecraft.network.FriendlyByteBuf;
import net.minecraftforge.api.distmarker.Dist;
import net.minecraftforge.fml.DistExecutor;
import net.minecraftforge.network.NetworkEvent;

import java.util.function.Supplier;

/** Paquete servidor -> cliente: "reproduce esta animacion ahora" (ver las constantes MODE_*). */
public class PlayAnimationPacket {
    public static final int MODE_GUARDIAN = 0;   // Guardian Calavera
    public static final int MODE_MOMENTO = 1;    // Momento Revil
    public static final int MODE_PREVIEW = 2;    // vista previa: las dos animaciones una tras otra
    public static final int MODE_STOP = 3;       // detener lo que se este reproduciendo

    private final int mode;

    public PlayAnimationPacket() {
        this(MODE_GUARDIAN);
    }

    public PlayAnimationPacket(int mode) {
        this.mode = mode;
    }

    public static void encode(PlayAnimationPacket msg, FriendlyByteBuf buf) {
        buf.writeByte(msg.mode);
    }

    public static PlayAnimationPacket decode(FriendlyByteBuf buf) {
        // un servidor con la version 1.0.0 no manda datos: se interpreta como Guardian Calavera
        return new PlayAnimationPacket(buf.isReadable() ? buf.readByte() : MODE_GUARDIAN);
    }

    public static void handle(PlayAnimationPacket msg, Supplier<NetworkEvent.Context> ctx) {
        final int mode = msg.mode;
        ctx.get().enqueueWork(() ->
                DistExecutor.unsafeRunWhenOn(Dist.CLIENT, () -> () -> ClientAnimation.start(mode)));
        ctx.get().setPacketHandled(true);
    }
}
