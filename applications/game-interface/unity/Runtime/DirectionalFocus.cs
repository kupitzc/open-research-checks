using System.Collections.Generic;
using UnityEngine;

namespace OpenGameInterface {
public static class DirectionalFocus {
    // Direction is a screen-space axis or diagonal; cursor and control rectangles share the same space.
    public static Vector2 Move(IReadOnlyList<Rect> controls, Vector2 cursor, Vector2Int direction) {
        if (direction == Vector2Int.zero) return cursor;
        int best=-1;float score=float.MaxValue;
        foreach(var rect in controls)if(rect.Contains(cursor)){cursor=rect.center;break;}
        for(int i=0;i<controls.Count;i++){
            Vector2 delta=controls[i].center-cursor;
            float along=Vector2.Dot(delta,direction);
            if(along<5)continue;
            float across=Mathf.Abs(delta.x*direction.y-delta.y*direction.x);
            float cost=along+across*2.5f;
            if(cost<score){best=i;score=cost;}
        }
        if(best>=0)cursor=controls[best].center;
        return cursor;
    }
}
}
