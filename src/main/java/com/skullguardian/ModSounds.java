package com.skullguardian;

import net.minecraft.resources.ResourceLocation;
import net.minecraft.sounds.SoundEvent;
import net.minecraftforge.registries.DeferredRegister;
import net.minecraftforge.registries.ForgeRegistries;
import net.minecraftforge.registries.RegistryObject;

public final class ModSounds {
    public static final DeferredRegister<SoundEvent> SOUNDS =
            DeferredRegister.create(ForgeRegistries.SOUND_EVENTS, SkullGuardianMod.MOD_ID);

    public static final RegistryObject<SoundEvent> ANIMATION = SOUNDS.register("animation",
            () -> SoundEvent.createVariableRangeEvent(new ResourceLocation(SkullGuardianMod.MOD_ID, "animation")));

    public static final RegistryObject<SoundEvent> MOMENTO = SOUNDS.register("momento",
            () -> SoundEvent.createVariableRangeEvent(new ResourceLocation(SkullGuardianMod.MOD_ID, "momento")));

    private ModSounds() {
    }
}
