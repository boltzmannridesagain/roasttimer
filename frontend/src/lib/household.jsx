import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { get } from './api.js'

// Who's using the app (guest or account), their kitchen and their chefs, shared by every page.
const HouseholdContext = createContext(null)

export function HouseholdProvider({ children }) {
  const [household, setHousehold] = useState(null)
  const [skills, setSkills] = useState([])
  const [categories, setCategories] = useState([])
  const [error, setError] = useState(null)
  const reload = useCallback(async () => {
    try {
      const [me, skillList, categoryList] = await Promise.all([get('me'), get('skills'), get('categories')])
      setHousehold(me)
      setSkills(skillList)
      setCategories(categoryList || [])
    } catch (e) {
      setError(e.message)
    }
  }, [])
  useEffect(() => { reload() }, [reload])
  return (
    <HouseholdContext.Provider value={{ household, skills, categories, reload, error }}>
      {children}
    </HouseholdContext.Provider>
  )
}

export function useHousehold() {
  return useContext(HouseholdContext)
}

// Category key -> name, for grouping dishes.
export function useCategoryNames() {
  const { categories } = useHousehold() || {}
  return Object.fromEntries((categories || []).map((c) => [c.key, c.name]))
}
