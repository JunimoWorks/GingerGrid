using System;
using System.IO;
using System.Text.Json;
using Microsoft.Xna.Framework;
using StardewModdingAPI;
using StardewValley;
using StardewValley.Locations;
using SObject = StardewValley.Object;

namespace GingerGrid.IslandSurvey;

public sealed class ModEntry : Mod
{
    public override void Entry(IModHelper helper)
    {
        helper.ConsoleCommands.Add("gingergrid_survey", "Record a read-only IslandWest snapshot.", Survey);
    }

    private void Survey(string command, string[] args)
    {
        if (!Context.IsWorldReady || Game1.currentLocation is not IslandWest loc)
        {
            Monitor.Log("Stand outside in IslandWest first.", LogLevel.Warn);
            return;
        }
        try
        {
            var device = ItemRegistry.Create<SObject>("(O)645");
            var mask = CollisionMask.All & ~(CollisionMask.Farmers | CollisionMask.Characters);
            int height = loc.Map.Layers[0].LayerHeight;
            int width = loc.Map.Layers[0].LayerWidth;
            var rows = new string[height];
            for (int y = 0; y < height; ++y)
            {
                var row = new char[width];
                for (int x = 0; x < width; ++x)
                {
                    var p = new Vector2(x, y);
                    bool enabled = loc.doesTileHaveProperty(x,y,"NoSprinklers","Back") != "T";
                    // No placementAction, hoe use, inventory modifications, or game saves.
                    bool site = enabled && device.canBePlacedHere(loc, p, mask);
                    var dirt = loc.GetHoeDirtAtTile(p);
                    bool ready = dirt != null
                        ? dirt.crop == null && !loc.IsTileOccupiedBy(p, mask & ~CollisionMask.TerrainFeatures)
                        : !loc.IsTileOccupiedBy(p,mask);
                    bool plant = enabled && ready && loc.isTilePassable(p)
                        && loc.doesTileHaveProperty(x,y,"Diggable","Back") != null
                        && loc.CanPlantSeedsHere("472",x,y,false,out _);
                    row[x] = plant ? (site ? '*' : '+') : (site ? '.' : '#');
                }
                rows[y] = new string(row);
            }
            var map = new { schema = "gingergrid.map.v1", name = "IslandWest-survey",
                origin = new int[]{0,0}, notes = "Current clear tiles. Game " + Game1.version, rows };
            string file = Path.Combine(Helper.DirectoryPath, $"survey-{DateTime.UtcNow:yyyyMMdd-HHmmss-fff}.json");
            File.WriteAllText(file, JsonSerializer.Serialize(map, new JsonSerializerOptions { WriteIndented=true }));
            Monitor.Log($"Saved {file}. Restrict the survey to accessible areas with adapt.py.", LogLevel.Info);
        }
        catch (Exception e)
        {
            Monitor.Log($"Survey failed: {e}", LogLevel.Error);
        }
    }
}
