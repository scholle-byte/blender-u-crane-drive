"""Static evaluated road surface in world coordinates, shared by a whole take."""
from bisect import bisect_right
from mathutils import Vector
from mathutils.geometry import barycentric_transform
from mathutils.bvhtree import BVHTree


class Surface:
    def __init__(self, obj, graph):
        evaluated = obj.evaluated_get(graph)
        mesh = evaluated.to_mesh()
        try:
            vertices = [evaluated.matrix_world @ v.co for v in mesh.vertices]
            if not vertices or not mesh.polygons:
                raise ValueError("Die Fahrbahn braucht eine Mesh-Oberfläche.")
            mesh.calc_loop_triangles()
            self.vertices = vertices
            self.flat = [Vector((v.x,v.y,0)) for v in vertices]
            self.triangles = []
            for triangle in mesh.loop_triangles:
                ids = tuple(triangle.vertices)
                a,b,c = (self.flat[i] for i in ids)
                if abs((b-a).cross(c-a).z)>1e-10:
                    self.triangles.append(ids)
            if not self.triangles:
                raise ValueError("Das Fahrbahn-Mesh hat keine befahrbare Oberfläche.")
            self.footprint = BVHTree.FromPolygons(self.flat,self.triangles,all_triangles=True)
            self.top = max(v.z for v in vertices) + 1
            self.tree = BVHTree.FromPolygons(vertices, [p.vertices[:] for p in mesh.polygons])
        finally:
            evaluated.to_mesh_clear()

    def height(self, point):
        start = Vector((point.x, point.y, self.top))
        hit = self.tree.ray_cast(start, (0,0,-1))[0]
        return hit.z if hit is not None else None


    def support(self, point, reach):
        height = self.height(point)
        if height is not None:
            return height
        # Extend the nearest road edge into the shoulder of narrow bridge decks.
        edge,_,index,_ = self.footprint.find_nearest((point.x,point.y,0), reach)
        if edge is None:
            return None
        ids = self.triangles[index]
        return barycentric_transform(edge, *(self.flat[i] for i in ids), *(self.vertices[i] for i in ids)).z


    def camera_floor(self, point, forward, scale, center):
        # Symmetric samples cancel constant grade. Leave 18 mm for mesh
        # creases and always respect the actual asphalt under the lens.
        smoothed = center
        for step, weight in ((1, 56), (2, 28), (3, 8), (4, 1)):
            offset = forward * (.75 * step / scale)
            a = self.support(point - offset, 10/scale)
            b = self.support(point + offset, 10/scale)
            if a is not None and b is not None:
                smoothed += weight * (a + b - 2*center) / 256
        return max(center, smoothed + .018/scale)


class Route(list):
    surface = None

    def build_stations(self, scale):
        self.stations = [0.]
        for prev, cur in zip(self,self[1:]):
            self.stations.append(self.stations[-1]+(cur[0]-prev[0]).length*scale)

        # Zero-phase binomial filter along the existing route. Preserve both
        # endpoints and constant-speed sections by reflecting path distances.
        last = len(self.stations)-1
        def extended(i):
            if last < 2:
                return self.stations[0]+i*(self.stations[1]-self.stations[0])
            if i < 0:
                return -self.stations[-i]
            if i > last:
                return 2*self.stations[last]-self.stations[2*last-i]
            return self.stations[i]
        self.follow_stations = [
            sum(w*extended(i+j-2) for j,w in enumerate((1,4,6,4,1)))/16
            for i in range(last+1)
        ]

    def at(self, station, scale):
        if station < 0 or station >= self.stations[-1]:
            i = 0 if station < 0 else -1
            pos, _, forward, right = self[i]
            direction = Vector((forward.x,forward.y,self.grades[i])).normalized()
            return pos + direction*((station-self.stations[i])/scale),forward,right
        i = bisect_right(self.stations,station)-1
        t = (station-self.stations[i])/(self.stations[i+1]-self.stations[i])
        pos = self[i][0].lerp(self[i+1][0],t)
        forward = self[i][2].lerp(self[i+1][2],t).normalized()
        return pos,forward,forward.cross(Vector((0,0,1)))

    def mount(self, station, lateral, scale):
        # Binomial contact weights give a one-metre standard deviation.
        height = slope = bank = 0.
        span = 1.1 / scale
        for offset, weight in enumerate((1, 8, 28, 56, 70, 56, 28, 8, 1), -4):
            distance = offset * .75
            pos, _, right = self.at(station + distance, scale)
            point = pos + right * (lateral / scale)
            z = point.z
            if self.surface:
                center = self.surface.support(point, 10 / scale)
                left = self.surface.support(point - right * span, 10 / scale)
                rhs = self.surface.support(point + right * span, 10 / scale)
                if center is not None:
                    z = center
                if left is not None and rhs is not None:
                    bank += weight * (rhs - left) / (2 * span)
            height += weight * z
            slope += weight * z * distance
        # Stations are arc lengths. Convert vertical rise per metre to grade.
        rise = min(.99, max(-.99, slope * scale / (256 * 2 * .75**2)))
        return height / 256, rise / (1 - rise**2)**.5, bank / 256
