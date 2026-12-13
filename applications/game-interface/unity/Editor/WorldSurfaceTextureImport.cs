using System;
using UnityEditor;
using UnityEngine;

// Bounded import configuration for exactly two optional CC0 color maps.
public sealed class WorldSurfaceTextureImport:AssetPostprocessor {
    static readonly string[] Paths={"Assets/Resources/WorldTextures/dirt_diff_1k.jpg","Assets/Resources/WorldTextures/concrete_wall_004_diff_1k.jpg"};
    static bool Owned(string path){return Array.IndexOf(Paths,path)>=0;}
    static void Configure(TextureImporter importer) {
        importer.textureType=TextureImporterType.Default;
        importer.sRGBTexture=true;importer.alphaSource=TextureImporterAlphaSource.None;
        importer.mipmapEnabled=true;importer.streamingMipmaps=false;importer.isReadable=false;
        importer.wrapMode=TextureWrapMode.Repeat;importer.filterMode=FilterMode.Trilinear;importer.anisoLevel=4;
        importer.maxTextureSize=1024;importer.textureCompression=TextureImporterCompression.Compressed;
        importer.compressionQuality=70;importer.crunchedCompression=false;
    }
    void OnPreprocessTexture(){if(Owned(assetPath))Configure((TextureImporter)assetImporter);}
    public static void Prepare() {
        foreach(string path in Paths) {
            var importer=AssetImporter.GetAtPath(path) as TextureImporter;
            if(importer==null)throw new InvalidOperationException("World surface candidate texture is missing: "+path);
            if(importer.textureType!=TextureImporterType.Default||!importer.sRGBTexture||!importer.mipmapEnabled||importer.isReadable||
               importer.streamingMipmaps||importer.alphaSource!=TextureImporterAlphaSource.None||importer.wrapMode!=TextureWrapMode.Repeat||
               importer.filterMode!=FilterMode.Trilinear||importer.anisoLevel!=4||importer.maxTextureSize!=1024||
               importer.textureCompression!=TextureImporterCompression.Compressed||importer.crunchedCompression||importer.compressionQuality!=70) {
                Configure(importer);importer.SaveAndReimport();
            }
        }
    }
}
